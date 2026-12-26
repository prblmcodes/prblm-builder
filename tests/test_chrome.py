"""Headers & Footers (v0.4): reusable items, site default, Builder page choices, canvas,
template tags, and the migration from 0.3's single Header & footer page."""
import json
import uuid

from django.contrib.auth import get_user_model
from django.template import Context, Template
from django.test import RequestFactory, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from wagtail.models import Page, Site

from prblm_builder.blocks.models import BuilderPage, SiteFooter, SiteHeader
from prblm_builder.blocks.sections.site import FooterBlock, HeaderBlock
from tests.helpers import editor_url
from tests.testapp.models import StandardPage


STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

def header_json(site_name):
    h = HeaderBlock()
    return json.dumps([{"type": "header", "value": {**h.get_prep_value(h.get_default()), "site_name": site_name}}])

def footer_json(text):
    f = FooterBlock()
    return json.dumps([{"type": "footer", "value": {**f.get_prep_value(f.get_default()), "description": text}}])

def set_chrome(header_name="Acme Header", footer_text="Acme Footer text"):
    """Create a site-default header + footer (used by other test modules too)."""
    h = SiteHeader.objects.create(name="Main header", is_default=True, content=header_json(header_name))
    f = SiteFooter.objects.create(name="Main footer", is_default=True, content=footer_json(footer_text))
    return h, f

def home():
    return Page.objects.get(depth=2)


@override_settings(STORAGES=STORAGES)
class HeadersFootersTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser("chrome-admin", "c@example.com", "pw")
        cls.home = Page.objects.get(depth=2)
        cls.page = StandardPage(title="Chrome page", slug="chrome-" + uuid.uuid4().hex[:5])
        cls.page.body = json.dumps([{"type": "heading", "value": "Hi", "id": "x1"}])
        cls.home.add_child(instance=cls.page)

    def setUp(self):
        self.client.force_login(self.admin)

    def builder(self, page):
        return self.client.get(editor_url(page.id))

    def chrome_html(self, page, kind="header"):
        src = self.builder(page).context[f"{kind}_src"]
        return self.client.get(src).content.decode() if src else ""

    # --- the items themselves ------------------------------------------------------
    def test_one_default_per_kind(self):
        a = SiteHeader.objects.create(name="A", is_default=True, content=header_json("A"))
        b = SiteHeader.objects.create(name="B", is_default=True, content=header_json("B"))
        a.refresh_from_db()
        self.assertFalse(a.is_default)
        self.assertTrue(b.is_default)
        self.assertEqual(str(b), "B (site default)")

    def test_new_header_starts_with_example_content(self):
        h = SiteHeader(name="New")
        self.assertEqual(len(h.content), 1)
        self.assertEqual(h.content[0].value["site_name"], "Your site name")

    def test_admin_lists_and_menu(self):
        html = self.client.get(reverse("wagtailadmin_home")).content.decode()
        self.assertIn('"prblm-builder-headers"', html)
        self.assertIn('"prblm-builder-footers"', html)
        self.assertNotIn("prblm-builder-chrome", html)            # 0.3 page is gone
        set_chrome()
        r = self.client.get(reverse("wagtailsnippets_prblm_builder_blocks_siteheader:list"))
        self.assertContains(r, "Main header")
        r = self.client.get(reverse("wagtailsnippets_prblm_builder_blocks_siteheader:add"))
        self.assertEqual(r.status_code, 200)

    # --- canvas ----------------------------------------------------------------------
    def test_no_chrome_without_default(self):
        r = self.builder(self.page)
        self.assertEqual(r.context["header_src"], "")

    def test_site_default_on_canvas_for_own_pages(self):
        set_chrome()
        self.assertIn("Acme Header", self.chrome_html(self.page))
        self.assertIn("Acme Footer text", self.chrome_html(self.page, "footer"))

    @override_settings(PRBLM_BUILDER_HEADER_TEMPLATE="testapp/header.html")
    def test_template_setting_wins_for_own_pages(self):
        set_chrome()
        html = self.chrome_html(self.page)
        self.assertIn("Header for Chrome page", html)
        self.assertNotIn("Acme Header", html)

    def test_new_page_canvas(self):
        set_chrome()
        r = self.client.get(reverse("wagtailadmin_pages:add", args=["testapp", "standardpage", self.home.pk]))
        self.assertTrue(r.context["header_src"])
        r = self.client.get(reverse("wagtailadmin_pages:add", args=["prblm_builder_blocks", "builderpage", self.home.pk]))
        self.assertIn("Acme Header", self.client.get(r.context["header_src"]).content.decode())

    # --- Builder page choices ------------------------------------------------------------
    def make_builder(self, **kw):
        page = BuilderPage(title="BP", slug="bp-" + uuid.uuid4().hex[:5], **kw)
        self.home.add_child(instance=page)
        return page

    @override_settings(PRBLM_BUILDER_HEADER_TEMPLATE="testapp/header.html")
    def test_builder_page_choices(self):
        set_chrome()
        other = SiteHeader.objects.create(name="Campaign", content=header_json("Campaign Header"))
        cases = {
            "default": "Acme Header",           # Builder page: plugin default even with a template setting
            "custom": "Campaign Header",
            "site": "Header for BP",            # the site's own template
        }
        for choice, expected in cases.items():
            with self.subTest(choice=choice):
                page = self.make_builder(header_choice=choice, header=other if choice == "custom" else None)
                self.assertIn(expected, self.chrome_html(page))
                live = self.client.get(page.url).content.decode()
                self.assertIn(expected, live)
        page = self.make_builder(header_choice="none")
        self.assertEqual(self.builder(page).context["header_src"], "")
        self.assertNotIn("Acme Header", self.client.get(page.url).content.decode())

    def test_custom_choice_without_a_header_falls_back_to_default(self):
        # The fields are hidden (edited via the builder sidebar's Page tab), so no hidden-field error:
        # a chosen header that was deleted simply falls back to the site default.
        set_chrome()
        page = self.make_builder(header_choice="custom")
        self.assertIn("Acme Header", self.chrome_html(page))

    # --- template tags ---------------------------------------------------------------------
    def test_template_tags(self):
        set_chrome()
        SiteHeader.objects.create(name="Campaign", content=header_json("Campaign Header"))
        request = RequestFactory().get("/")
        out = Template('{% load prblm_blocks %}{% prblm_header %}|{% prblm_footer %}|{% prblm_header "Campaign" %}').render(
            Context({"request": request}))
        self.assertIn("Acme Header", out)
        self.assertIn("Acme Footer text", out)
        self.assertIn("Campaign Header", out)
        self.assertEqual(out.count("blocks.css"), 1)

    def test_template_tags_empty_without_items(self):
        out = Template("{% load prblm_blocks %}[{% prblm_header %}]").render(Context({}))
        self.assertEqual(out, "[]")


class MigrationFrom03Tests(TransactionTestCase):
    """The 0.3 Header & footer page (SiteChrome) becomes default SiteHeader/SiteFooter."""

    def test_site_chrome_migrated(self):
        from django.db import connection
        from django.db.migrations.executor import MigrationExecutor

        app = "prblm_builder_blocks"
        executor = MigrationExecutor(connection)
        executor.migrate([(app, "0001_initial")])
        old_apps = executor.loader.project_state([(app, "0001_initial")]).apps
        Site = old_apps.get_model("wagtailcore", "Site")
        SiteChrome = old_apps.get_model(app, "SiteChrome")
        site = Site.objects.get(is_default_site=True)
        SiteChrome.objects.create(site=site, header=header_json("Old Header"),
                                  footer=footer_json("Old footer text"))

        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(executor.loader.graph.leaf_nodes())

        header = SiteHeader.objects.get()
        self.assertTrue(header.is_default)
        self.assertEqual(header.content[0].value["site_name"], "Old Header")
        footer = SiteFooter.objects.get()
        self.assertTrue(footer.is_default)
        self.assertIn("Old footer text", footer.render())


@override_settings(STORAGES=STORAGES)
class PageOptionsTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("po5", "po5@example.com", "pw"))
        from tests.test_chrome import set_chrome, header_json
        from prblm_builder.blocks.models import SiteHeader
        set_chrome()
        self.campaign = SiteHeader.objects.create(name="Campaign", content=header_json("Campaign Header"))

    def builder_page(self, **kw):
        from prblm_builder.blocks.models import BuilderPage
        return Page.objects.get(depth=2).add_child(
            instance=BuilderPage(title="BP", slug="bp-" + uuid.uuid4().hex[:5], **kw))

    def builder(self, page):
        return self.client.get(editor_url(page.id))

    def test_builder_page_gets_header_and_footer_dropdowns(self):
        page = self.builder_page(header_choice="custom", header=self.campaign)
        r = self.builder(page)
        opts = {o["name"]: o for o in r.context["page_options"]}
        self.assertEqual(set(opts), {"header", "footer"})
        self.assertEqual(opts["header"]["value"], f"id:{self.campaign.pk}")
        values = [c["value"] for c in opts["header"]["choices"]]
        self.assertEqual(values[:2], ["default", "none"])
        self.assertIn(f"id:{self.campaign.pk}", values)
        self.assertIn("Site default (Main header)", [c["label"] for c in opts["header"]["choices"]])
        self.assertContains(r, 'role="tab"')
        self.assertContains(r, 'data-chrome="header"')

    @override_settings(PRBLM_BUILDER_HEADER_TEMPLATE="testapp/header.html")
    def test_site_template_choice_only_when_configured(self):
        r = self.builder(self.builder_page())
        header = [o for o in r.context["page_options"] if o["name"] == "header"][0]
        self.assertIn("site:testapp/header.html", [c["value"] for c in header["choices"]])

    def own_page(self):
        return Page.objects.get(depth=1).add_child(
            instance=StandardPage(title="S", slug="s-" + uuid.uuid4().hex[:5]))

    def test_own_page_types_get_information_only(self):
        r = self.builder(self.own_page())
        opts = {o["name"]: o for o in r.context["page_options"]}
        self.assertEqual(set(opts), {"header", "footer"})
        self.assertNotIn("choices", opts["header"])                       # nothing to choose
        self.assertIn("Main header", opts["header"]["info"])              # the site default
        self.assertIn("{% prblm_header %}", opts["header"]["info"])
        self.assertFalse(r.context["page_options_editable"])
        self.assertContains(r, 'role="tab"')
        self.assertContains(r, "pb-opt-info")
        self.assertNotContains(r, 'class="pb-opt-select"')
        self.assertNotContains(r, "Saved with the page (Save draft")

    @override_settings(PRBLM_BUILDER_HEADER_TEMPLATE="testapp/header.html")
    def test_information_names_the_template_setting(self):
        r = self.builder(self.own_page())
        header = [o for o in r.context["page_options"] if o["name"] == "header"][0]
        self.assertIn("testapp/header.html", header["hint"])          # developer hint (0.8)
        self.assertIn("shared header", header["info"])

    def test_information_without_any_header(self):
        from prblm_builder.blocks.models import SiteFooter, SiteHeader
        SiteHeader.objects.all().delete(); SiteFooter.objects.all().delete()
        r = self.builder(self.own_page())
        header = [o for o in r.context["page_options"] if o["name"] == "header"][0]
        self.assertIn("PRBLM_BUILDER_HEADER_TEMPLATE", header["hint"])
        self.assertIn("No header is shown", header["info"])

    def test_page_option_fields_are_in_the_form_but_hidden(self):
        page = self.builder_page()
        html = self.client.get(reverse("wagtailadmin_pages:edit", args=[page.id])).content.decode()
        # 6 panels (choice, chosen one, site template — header and footer) + the CSS rule
        self.assertEqual(html.count("data-prblm-page-option"), 6 + 1)
        self.assertIn('name="header_choice"', html)

    def test_unsaved_choice_previewed_on_canvas(self):
        page = self.builder_page()
        base = reverse("prblm_builder:preview") + f"?page={page.id}&chrome=header"
        self.assertContains(self.client.get(base), "Acme Header")
        r = self.client.get(base + "&options=" + json.dumps({"header": f"id:{self.campaign.pk}"}))
        self.assertContains(r, "Campaign Header")
        r = self.client.get(base + "&options=" + json.dumps({"header": "none"}))
        # An empty frame (the canvas hides it), not an error page.
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("Header", r.content.decode().split("<body", 1)[1])

    def test_choice_saves_through_the_edit_form(self):
        from prblm_builder.blocks.models import BuilderPage
        page = self.builder_page()
        url = reverse("wagtailadmin_pages:edit", args=[page.id])
        r = self.client.post(url, {"title": "BP", "slug": page.slug, "body-count": "0",
                                   "header_choice": "custom", "header": str(self.campaign.pk),
                                   "footer_choice": "none", "footer": ""})
        self.assertEqual(r.status_code, 302)
        saved = BuilderPage.objects.get(pk=page.pk).get_latest_revision_as_object()
        self.assertEqual((saved.header_choice, saved.header_id, saved.footer_choice),
                         ("custom", self.campaign.pk, "none"))


@override_settings(STORAGES=STORAGES, PRBLM_BUILDER_HEADER_TEMPLATE="testapp/header.html")
class ChromeSourceTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        self.client.force_login(get_user_model().objects.create_superuser("cs", "cs@example.com", "pw"))
        from tests.testapp.models import StandardPage
        self.page = Page.objects.get(depth=2).add_child(instance=StandardPage(title="Own", slug="own-cs", body="[]"))

    def header_info(self):
        from django.urls import reverse
        r = self.client.get(editor_url(self.page.id))
        return [o for o in r.context["page_options"] if o["name"] == "header"][0]

    def test_site_template(self):
        from prblm_builder import chrome
        self.assertEqual(chrome.source("header", None, self.page), ("template", "testapp/header.html"))
        info = self.header_info()
        self.assertIn("shared header", info["info"])
        self.assertIn("testapp/header.html", info["hint"])

    def test_page_type_decides_in_code(self):
        from wagtail import hooks
        from prblm_builder import chrome

        def own(kind, request, page, model):
            return "<header>Landing header</header>" if kind == "header" else ""
        with hooks.register_temporarily("prblm_builder_chrome_for_page", own):
            self.assertEqual(chrome.source("header", None, self.page), ("page", True))
            self.assertEqual(chrome.source("footer", None, self.page), ("page", False))
            info = self.header_info()
            # It can't know whether the hook's header is shared: no claim either way.
            self.assertIn("sets its header in code", info["info"])
            self.assertNotIn("not shared", info["info"])
            self.assertNotIn("testapp/header.html", info["info"] + info["hint"])

    def test_page_type_hook_can_say_its_header_is_shared(self):
        from wagtail import hooks
        from prblm_builder import chrome

        def shared(kind, request, page, model):
            if kind == "header":
                return chrome.Shared("<header>Site header</header>", template="includes/header.html")
            return chrome.Shared("")                   # nothing: same as ""
        with hooks.register_temporarily("prblm_builder_chrome_for_page", shared):
            self.assertEqual(chrome.source("header", None, self.page), ("shared", "includes/header.html"))
            self.assertEqual(chrome.source("footer", None, self.page), ("page", False))
            self.assertEqual(str(chrome.html("header", None, self.page)), "<header>Site header</header>")
            info = self.header_info()
            self.assertIn("shared header", info["info"])
            self.assertIn("includes/header.html", info["hint"])


@override_settings(STORAGES=STORAGES)
class BuilderPageAndChromeTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("bp", "bp@example.com", "pw"))

    def builder_page(self, **kw):
        from prblm_builder.blocks.models import BuilderPage
        page = home().add_child(instance=BuilderPage(title="B", slug="b-" + uuid.uuid4().hex[:5], body="[]", **kw))
        page.save_revision().publish()
        return page

    def test_fixed_header_offset(self):
        html = self.client.get(self.builder_page().url).content.decode()
        self.assertIn('class="prblm-header-slot"', html)
        self.assertIn("padding-top:var(--prblm-header-offset,0px)", html)

    @override_settings(PRBLM_BUILDER_HEADER_TEMPLATE="testapp/empty.html")
    def test_empty_header_takes_no_frame(self):
        page = self.builder_page(header_choice="site")
        html = self.client.get(editor_url(page.id)).content.decode()
        self.assertIn('data-chrome="header" data-chrome-base', html)
        self.assertIn('data-src="" scrolling="no" title="Site header"', html)

    def test_library_usage_and_filter(self):
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn('data-filter="unused"', html)
        self.assertIn('data-used="0"', html)
