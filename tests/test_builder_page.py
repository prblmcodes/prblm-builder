"""Phase 6: the ready-made Builder page type."""
import json
import uuid
from io import StringIO

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from wagtail import blocks
from wagtail.models import Page

from prblm_builder import registry
from prblm_builder.blocks import builder_blocks
from prblm_builder.blocks.fields import BuilderBodyField, body_blocks, extra_blocks
from prblm_builder.blocks.models import BuilderPage
from tests.helpers import editor_url, seed
from tests.test_chrome import set_chrome
from tests.testapp.models import RestrictedHome, StandardPage


STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


@override_settings(STORAGES=STORAGES)
class BuilderPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser("bp-admin", "bp@example.com", "pw")
        cls.home = Page.objects.get(depth=2)
        _f, sb = registry.stream_block_for(BuilderPage)
        body = seed(sb, "hero", "h1") + seed(sb, "faq", "f1")
        cls.page = cls.home.add_child(instance=BuilderPage(
            title="Landing", slug="landing", body=json.dumps(body), search_description="Desc"))
        cls.page.save_revision().publish()

    def setUp(self):
        self.client.force_login(self.admin)

    def test_has_all_builtin_blocks_and_the_builder(self):
        _f, sb = registry.stream_block_for(BuilderPage)
        builtins = [n for n, _ in builder_blocks()]
        self.assertEqual(list(sb.child_blocks)[:len(builtins)], builtins)   # + site extras
        self.assertIn(BuilderPage, registry.enabled_page_models())
        from prblm_builder.panels import LayoutBuilderPanel
        first = BuilderPage.get_edit_handler().children[0]
        self.assertEqual(first.heading, "Content")
        self.assertIsInstance(first.children[0], LayoutBuilderPanel)

    def test_creatable_by_default(self):
        self.assertTrue(BuilderPage.is_creatable)
        self.assertIn(BuilderPage, self.home.specific_class.creatable_subpage_models())

    def test_renders_standalone_page(self):
        r = self.client.get(self.page.url)
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertTrue(html.lstrip().startswith("<!doctype html>"))
        self.assertIn("<title>Landing</title>", html)
        self.assertIn('content="Desc"', html)
        self.assertIn("Your main headline", html)
        self.assertIn("Frequently asked questions", html)
        self.assertEqual(html.count("blocks.css"), 1)

    def test_page_shows_site_chrome(self):
        set_chrome()
        html = self.client.get(self.page.url).content.decode()
        self.assertIn("Acme Header", html)
        self.assertIn("Acme Footer text", html)

    def test_add_page_form(self):
        url = reverse("wagtailadmin_pages:add", args=["prblm_builder_blocks", "builderpage", self.home.pk])
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'id="pb-canvas"')     # the builder on a new page

    @override_settings(PRBLM_BUILDER_PAGE_TYPE=False)
    def test_hide_setting(self):
        apps.get_app_config("prblm_builder_blocks").ready()
        try:
            self.assertFalse(BuilderPage.is_creatable)
            self.assertNotIn(BuilderPage, self.home.specific_class.creatable_subpage_models())
            self.assertEqual(self.client.get(self.page.url).status_code, 200)   # still served
        finally:
            BuilderPage.is_creatable = True


@override_settings(STORAGES=STORAGES, PRBLM_BUILDER_PREVIEW_CSS=["css/site.css"],
                   PRBLM_BUILDER_PREVIEW_JS=["js/site.js"], PRBLM_BUILDER_PREVIEW_BODY_CLASS="site-body",
                   PRBLM_BUILDER_HEADER_TEMPLATE="testapp/header.html")
class BuilderPageSiteAssetsTests(TestCase):
    """A live Builder page loads the site's CSS / JS only when it shows the site's own
    header / footer or contains the site's own blocks."""

    def make(self, body=(), **kw):
        import json
        import uuid
        from wagtail.models import Page
        from prblm_builder.blocks.models import BuilderPage
        page = Page.objects.get(depth=2).add_child(instance=BuilderPage(
            title="SA", slug="sa-" + uuid.uuid4().hex[:5], body=json.dumps(list(body)), **kw))
        page.save_revision().publish()
        return self.client.get(page.url).content.decode()

    HERO = {"type": "hero", "id": "h1", "value": {"heading": "Hi"}}
    NOTE = {"type": "note", "id": "n1", "value": "A site block"}

    def assert_site_assets(self, html, present):
        check = self.assertIn if present else self.assertNotIn
        check("css/site.css", html)
        check("js/site.js", html)
        check("site-body", html)

    def test_builtin_only_page_stays_self_contained(self):
        self.assert_site_assets(self.make([self.HERO]), False)

    def test_site_header_loads_site_assets(self):
        html = self.make([self.HERO], header_choice="site")
        self.assert_site_assets(html, True)
        # the site's CSS comes before the blocks' CSS, so built-in styles win ties
        self.assertLess(html.index("css/site.css"), html.index("blocks/blocks.css"))

    @override_settings(PRBLM_BUILDER_FOOTER_TEMPLATE="testapp/header.html")
    def test_site_footer_loads_site_assets(self):
        self.assert_site_assets(self.make([self.HERO], footer_choice="site"), True)

    def test_site_block_loads_site_assets(self):
        self.assert_site_assets(self.make([self.HERO, self.NOTE]), True)

    @override_settings(PRBLM_BUILDER_HEADER_TEMPLATE="")
    def test_site_choice_without_template_stays_self_contained(self):
        self.assert_site_assets(self.make([self.HERO], header_choice="site"), False)


@override_settings(STORAGES=STORAGES, PRBLM_BUILDER_HEADER_TEMPLATE="testapp/header.html",
                   PRBLM_BUILDER_PREVIEW_BODY_ATTRS={"x-data": "{ showModal: false }"},
                   PRBLM_BUILDER_PREVIEW_HTML_ATTRS={"data-theme": "dark"})
class BuilderPageAttrsTests(TestCase):
    def page(self, **kw):
        from prblm_builder.blocks.models import BuilderPage
        page = Page.objects.get(depth=2).add_child(instance=BuilderPage(
            title="A", slug="a-" + uuid.uuid4().hex[:5], body=json.dumps([]), **kw))
        page.save_revision().publish()
        return self.client.get(page.url).content.decode()

    def test_attrs_when_site_assets_are_used(self):
        html = self.page(header_choice="site")
        self.assertIn('data-theme="dark"', html)
        self.assertIn('x-data="{ showModal: false }"', html)
        self.assertNotIn("prblm-canvas", html)                     # a live page, not a preview

    def test_no_attrs_on_self_contained_page(self):
        self.assertNotIn("showModal", self.page())


class PageParentsTests(TestCase):
    def test_builder_page_allowed_under_listed_parent(self):
        self.assertIn(BuilderPage, RestrictedHome.clean_subpage_models())
        self.assertIn(StandardPage, RestrictedHome.clean_subpage_models())   # own rules kept
        home = Page.objects.get(depth=2).add_child(instance=RestrictedHome(title="RH", slug="rh"))
        self.assertIn(BuilderPage, home.specific.creatable_subpage_models())

    def test_unrestricted_parents_untouched(self):
        self.assertIsNone(getattr(StandardPage, "subpage_types", None))

    def test_unknown_parent_warns(self):
        from prblm_builder.blocks.checks import page_parents
        with override_settings(PRBLM_BUILDER_PAGE_PARENTS=["nope.Missing", "testapp.RestrictedHome"]):
            ids = [w.id for w in page_parents(None)]
        self.assertEqual(ids, ["prblm_builder_blocks.W001"])


@override_settings(STORAGES=STORAGES)
class ExtraBlocksTests(TestCase):
    def test_builder_page_has_site_block(self):
        _f, sb = registry.stream_block_for(BuilderPage)
        self.assertIn("note", sb.child_blocks)
        self.assertEqual(len(sb.child_blocks), len(builder_blocks()) + 2)   # note + site_card
        kinds = {k: [n for _g, items in groups for (n, _b, _l) in items]
                 for k, groups in registry.palette_sections(sb)}
        self.assertIn("note", kinds[registry.KIND_SITE])             # shown as a site block

    def test_no_migration_inside_the_plugin(self):
        out = StringIO()
        call_command("makemigrations", "prblm_builder_blocks", "--check", "--dry-run", stdout=out)
        self.assertIn("No changes detected", out.getvalue())

    def test_field_describes_itself_as_builtins_only(self):
        field = BuilderPage._meta.get_field("body")
        _name, path, args, kwargs = field.deconstruct()
        self.assertEqual(path, "wagtail.fields.StreamField")
        plain = BuilderBodyField(builder_blocks(), blank=True)
        self.assertEqual((args, kwargs), plain.deconstruct()[2:])

    def test_setting_forms_and_errors(self):
        self.assertEqual(extra_blocks(None), [])
        [(name, block)] = extra_blocks([("note", "tests.testapp.blocks.NoteBlock")])
        self.assertIsInstance(block, blocks.CharBlock)
        with self.assertRaises(ImproperlyConfigured):
            extra_blocks([("x", "no.such.Block")])
        with self.assertRaises(ImproperlyConfigured):
            extra_blocks(["just-a-string-entry"])
        with self.assertRaises(ImproperlyConfigured):
            body_blocks(builder_blocks(), [("hero", "tests.testapp.blocks.NoteBlock")])

    def test_layout_palette_offers_site_block(self):
        admin = get_user_model().objects.create_superuser("po", "po@example.com", "pw")
        self.client.force_login(admin)
        page = Page.objects.get(depth=2).add_child(instance=BuilderPage(title="BP", slug="bp-po"))
        r = self.client.get(editor_url(page.id))
        self.assertContains(r, 'data-type="note"')
        self.assertContains(r, "Your site&#x27;s blocks")
