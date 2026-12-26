"""The site's own header / footer templates (2.2): ``PRBLM_BUILDER_HEADER_TEMPLATE`` /
``_FOOTER_TEMPLATE`` also take several by name; a Header / Footer can show one of them
(a card in the Add gallery); Builder pages list each one; with several, the canvas of the
site's own page types uses the one the site-default Header points to, else the first."""
import json
import uuid

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from wagtail.models import Page

from prblm_builder import chrome
from prblm_builder.blocks import chrome as bchrome
from prblm_builder.blocks.models import BuilderPage, SiteHeader

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
MAIN, CAMPAIGN = "testapp/header.html", "testapp/header_campaign.html"
SEVERAL = {"Main": MAIN, "Campaign": CAMPAIGN}


class SettingFormsTests(TestCase):
    @override_settings(PRBLM_BUILDER_HEADER_TEMPLATE=MAIN)
    def test_one_template_as_before(self):
        self.assertEqual(chrome.templates("header"), [("", MAIN)])
        self.assertEqual(chrome.template_name("header"), MAIN)

    @override_settings(PRBLM_BUILDER_HEADER_TEMPLATE=SEVERAL)
    def test_several_by_name(self):
        self.assertEqual(chrome.templates("header"), [("Main", MAIN), ("Campaign", CAMPAIGN)])
        self.assertEqual(chrome.template_name("header"), MAIN)            # the first…
        self.assertTrue(chrome.is_registered("header", CAMPAIGN))
        self.assertFalse(chrome.is_registered("header", "testapp/standard_page.html"))
        self.assertEqual(chrome.template_label("header", CAMPAIGN), "Campaign")

    @override_settings(PRBLM_BUILDER_HEADER_TEMPLATE=SEVERAL)
    def test_canvas_uses_the_default_headers_template(self):
        """…unless the site-default Header shows one of them."""
        SiteHeader.objects.create(name="Camp", is_default=True, site_template=CAMPAIGN)
        self.assertEqual(chrome.template_name("header"), CAMPAIGN)

    @override_settings(PRBLM_BUILDER_HEADER_TEMPLATE=SEVERAL)
    def test_a_builtin_default_doesnt_change_the_canvas(self):
        SiteHeader.objects.create(name="Built-in", is_default=True)
        self.assertEqual(chrome.template_name("header"), MAIN)

    @override_settings(PRBLM_BUILDER_HEADER_TEMPLATE="",
                       PRBLM_BUILDER_PREVIEW_SITES={"shop": {"header_template": {"Shop": CAMPAIGN}}})
    def test_per_site_templates_are_registered_too(self):
        self.assertEqual(chrome.all_templates("header"), [("Shop", CAMPAIGN)])
        self.assertTrue(chrome.is_registered("header", CAMPAIGN))


@override_settings(STORAGES=STORAGES, PRBLM_BUILDER_HEADER_TEMPLATE=SEVERAL)
class SiteTemplateHeaderTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("st", "st@example.com", "pw"))
        self.add = reverse("wagtailsnippets_prblm_builder_blocks_siteheader:add")

    def test_gallery_has_a_card_per_site_template(self):
        html = self.client.get(self.add).content.decode()
        self.assertEqual(html.count('class="pbd-card"'), 3 + 2)
        self.assertIn("Your site&#x27;s header: Campaign", html)
        self.assertIn("site_template=testapp%2Fheader_campaign.html", html)
        self.assertIn("chrome=header&amp;site_template=testapp/header_campaign.html", html)

    def test_form_has_the_template_instead_of_the_content(self):
        r = self.client.get(self.add + "?site_template=" + CAMPAIGN)
        form = r.context["form"]
        self.assertNotIn("content", form.fields)
        self.assertEqual(form.initial["site_template"], CAMPAIGN)
        self.assertEqual([c for c, _l in form.fields["site_template"].choices], [MAIN, CAMPAIGN])
        # An unregistered path in the URL is ignored: the normal (design) form.
        form = self.client.get(self.add + "?site_template=testapp/standard_page.html").context["form"]
        self.assertIn("content", form.fields)
        self.assertNotIn("site_template", form.fields)

    def test_saving_and_rendering(self):
        r = self.client.post(self.add + "?site_template=" + CAMPAIGN,
                             {"name": "Campaign", "site_template": CAMPAIGN, "is_default": "on"})
        self.assertEqual(r.status_code, 302)
        obj = SiteHeader.objects.get(name="Campaign")
        self.assertEqual(obj.site_template, CAMPAIGN)
        html = obj.render(RequestFactory().get("/"))
        self.assertIn("campaign-header", html)
        # Editing it keeps the template form (no content).
        edit = reverse("wagtailsnippets_prblm_builder_blocks_siteheader:edit", args=[obj.pk])
        self.assertNotIn("content", self.client.get(edit).context["form"].fields)

    def test_preview_only_renders_registered_templates(self):
        base = reverse("prblm_builder:preview") + "?chrome=header&site_template="
        self.assertContains(self.client.get(base + CAMPAIGN), "campaign-header")
        self.assertEqual(self.client.get(base + "testapp/standard_page.html").status_code, 404)


@override_settings(STORAGES=STORAGES, PRBLM_BUILDER_HEADER_TEMPLATE=SEVERAL)
class BuilderPageChoiceTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("bp", "bp@example.com", "pw"))

    def page(self, **kw):
        return Page.objects.get(depth=1).add_child(
            instance=BuilderPage(title="BP", slug="bp-" + uuid.uuid4().hex[:5], **kw))

    def options(self, page):
        r = self.client.get(reverse("wagtailadmin_pages:edit", args=[page.pk]))
        return {o["name"]: o for o in r.context["page_options"]}["header"]

    def test_each_template_is_a_choice(self):
        opt = self.options(self.page(header_choice="site", header_site_template=CAMPAIGN))
        labels = {c["value"]: c["label"] for c in opt["choices"]}
        self.assertEqual(labels[f"site:{MAIN}"], "My site's own: Main")
        self.assertEqual(labels[f"site:{CAMPAIGN}"], "My site's own: Campaign")
        self.assertEqual(opt["value"], f"site:{CAMPAIGN}")
        site = next(c for c in opt["choices"] if c["value"] == f"site:{CAMPAIGN}")
        self.assertEqual(site["set"]["header_site_template"], CAMPAIGN)

    def test_shows_the_chosen_one(self):
        req = RequestFactory().get("/")
        html = bchrome.for_page("header", req, self.page(header_choice="site", header_site_template=CAMPAIGN))
        self.assertIn("campaign-header", html)

    def test_chosen_before_22_shows_the_first(self):
        req = RequestFactory().get("/")
        page = self.page(header_choice="site")
        self.assertEqual(bchrome.option_value("header", page), f"site:{MAIN}")
        self.assertIn("site-header", bchrome.for_page("header", req, page))

    def test_unsaved_choice_on_the_canvas_only_if_registered(self):
        page = self.page()
        base = reverse("prblm_builder:preview") + f"?page={page.pk}&chrome=header&options="
        self.assertContains(self.client.get(base + json.dumps({"header": f"site:{CAMPAIGN}"})), "campaign-header")
        r = self.client.get(base + json.dumps({"header": "site:testapp/standard_page.html"}))
        self.assertContains(r, "site-header")         # not that template: the first registered one
        self.assertNotContains(r, "standard-page")

    def test_a_site_template_header_needs_the_sites_css(self):
        obj = SiteHeader.objects.create(name="Camp", site_template=CAMPAIGN)
        self.assertTrue(bchrome.needs_site_assets(self.page(header_choice="custom", header=obj)))
        self.assertFalse(bchrome.needs_site_assets(self.page()))


@override_settings(STORAGES=STORAGES, PRBLM_BUILDER_HEADER_TEMPLATE=SEVERAL)
class FormPreviewTests(TestCase):
    """The live preview on the Header / Footer form (``blocks.views.chrome_preview``)."""

    def setUp(self):
        self.user = get_user_model().objects.create_superuser("fp", "fp@example.com", "pw")
        self.client.force_login(self.user)
        self.url = reverse("prblm_builder_blocks_chrome_preview", args=["header"])

    def test_panel_is_on_the_form(self):
        add = reverse("wagtailsnippets_prblm_builder_blocks_siteheader:add") + "?design=minimal"
        html = self.client.get(add).content.decode()
        self.assertIn("data-pbc", html)
        self.assertIn(self.url, html)
        self.assertIn("chrome-preview.js", html)

    def test_renders_the_unsaved_content(self):
        data = {"content-count": "1", "content-0-deleted": "", "content-0-order": "0",
                "content-0-type": "header", "content-0-id": "x",
                "content-0-value-design": "minimal", "content-0-value-background": "light",
                "content-0-value-site_name": "Typed just now", "content-0-value-menu-count": "0"}
        r = self.client.post(self.url, data)
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn("Typed just now", html)
        self.assertIn("pbk-header--minimal", html)

    def test_renders_a_registered_site_template_only(self):
        self.assertContains(self.client.post(self.url, {"site_template": CAMPAIGN}), "campaign-header")
        r = self.client.post(self.url, {"site_template": "testapp/standard_page.html"})
        self.assertNotContains(r, "standard-page")

    def test_needs_permission_and_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.client.post(reverse("prblm_builder_blocks_chrome_preview",
                                                  args=["nothing"])).status_code, 404)
        staff = get_user_model().objects.create_user("st2", "st2@example.com", "pw")
        from django.contrib.auth.models import Permission
        staff.user_permissions.add(Permission.objects.get(codename="access_admin"))
        self.client.force_login(staff)
        r = self.client.post(self.url, {"site_template": CAMPAIGN})
        # Wagtail's admin answers a PermissionDenied with a redirect to the dashboard.
        self.assertIn(r.status_code, (302, 403))
        self.assertNotIn("campaign-header", r.content.decode())
