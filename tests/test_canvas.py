"""The canvas: section settings, copy & paste, drafts, preview frames."""
import json
import re
import uuid
from pathlib import Path
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from wagtail import blocks
from wagtail.models import Page, Site

from prblm_builder import previews, registry, settings as cfg, sites
from prblm_builder.compat import HAS_FORM_LAYOUT
from tests.helpers import builder_js, config, editor_url, section_post
from tests.testapp.models import StandardPage


STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

def stream():
    return registry.stream_block_for(StandardPage)[1]

STATIC = Path(__file__).resolve().parent.parent / "prblm_builder" / "static" / "prblm_builder"

def home():
    return Page.objects.get(depth=2)

ROOT = Path(__file__).resolve().parent.parent


@override_settings(STORAGES=STORAGES)
class SectionSettingsTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("ss", "ss@example.com", "pw"))

    def make_page(self, body):
        page = StandardPage(title="S", slug="s-" + uuid.uuid4().hex[:5])
        page.body = json.dumps(body)
        Page.objects.get(depth=1).add_child(instance=page)
        return page

    def test_setting_names_of_a_site_block(self):
        from prblm_builder.mixins import builder_setting_names
        banner = stream().child_blocks["banner"]
        self.assertEqual(builder_setting_names(banner), ["tone", "show_border"])   # unknown name skipped
        self.assertEqual(registry.swatch_choices(banner), {})            # tone isn't a background
        self.assertEqual(builder_setting_names(stream().child_blocks["heading"]), [])

    def test_builtin_background_is_shown_as_swatches(self):
        from prblm_builder.blocks.sections.heroes import HeroBlock
        self.assertEqual(list(registry.swatch_choices(HeroBlock())), ["background"])

    @skipUnless(HAS_FORM_LAYOUT, "Wagtail 8.1+ settings area")
    def test_content_tab_puts_settings_in_collapsed_area(self):
        from prblm_builder.blocks.sections.heroes import HeroBlock
        layout = HeroBlock().meta.form_layout
        self.assertEqual(layout.settings, ["background", "anchor_id"])
        self.assertNotIn("background", layout.children)
        self.assertEqual(stream().child_blocks["banner"].meta.form_layout.settings, ["tone", "show_border"])

    def test_editor_tells_the_builder_which_fields_are_settings(self):
        page = self.make_page([{"type": "banner", "id": "b1",
                                "value": {"title": "Hi", "tone": "loud", "show_border": True}}])
        r = self.client.get(editor_url(page.id))
        self.assertEqual(config(r)["settings"]["banner"]["names"], ["tone", "show_border"])
        self.assertNotIn("heading", config(r)["settings"])
        self.assertContains(r, "data-pb-settings")                 # the "Section settings" group

    def test_invalid_setting_is_a_form_error_and_keeps_new_sections(self):
        """A section setting is a field of Wagtail's form: an invalid one is a form error,
        and the save's record of new demo sections comes back with the form."""
        home = Page.objects.get(depth=2)
        url = reverse("wagtailadmin_pages:add", args=["testapp", "standardpage", home.pk])
        seeded = json.dumps({"b1": {"hash": "h", "fields": {}}})
        r = self.client.post(url, {"title": "T", "slug": "t-x", "body-count": "1", "_pb_seeded": seeded,
                                   **section_post("body", 0, "banner", {"title": "Hi", "tone": "not-a-choice"},
                                                  "b1")})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(StandardPage.objects.filter(slug="t-x").exists())
        self.assertEqual(r.context["restore_seeded"], seeded)

    def test_preview_shows_unsaved_settings(self):
        page = self.make_page([{"type": "banner", "id": "b1", "value": {"title": "Hi", "tone": "calm", "show_border": False}}])
        url = reverse("prblm_builder:preview") + f"?page={page.id}"
        def preview(tone):
            return self.client.post(url, {"body-count": "1", **section_post(
                "body", 0, "banner", {"title": "Hi", "tone": tone}, "b1")})
        self.assertContains(preview("calm"), "tone-calm")
        self.assertContains(preview("loud"), "tone-loud")

    def test_changing_settings_keeps_not_edited_badge(self):
        from prblm_builder.blocks.sections.heroes import HeroBlock
        block = HeroBlock()
        value = block.get_prep_value(block.get_default())
        value["background"] = "dark"
        self.assertTrue(previews.is_unedited(block, "hero", value))

    def test_settings_are_shown_in_the_section_editor(self):
        js = builder_js()
        self.assertIn("function showSettings", js)
        self.assertNotIn('data-act="settings"', js)                 # no separate popover


@override_settings(STORAGES=STORAGES)
class SwatchColorTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("sw", "sw@example.com", "pw"))

    def swatches_for(self, page):
        return config(self.client.get(editor_url(page.id)))["settings"]

    def test_builtin_swatches_follow_the_theme(self):
        from wagtail.models import Site
        from prblm_builder.blocks.models import BuilderPage, ThemeSettings
        ThemeSettings.objects.update_or_create(site=Site.objects.get(is_default_site=True),
                                               defaults={"brand_color": "#e91e8c", "dark_background_color": "#2a0f1f"})
        page = Page.objects.get(depth=2).add_child(instance=BuilderPage(title="T", slug="t-sw"))
        colors = self.swatches_for(page)["hero"]["swatches"]["background"]
        self.assertEqual(colors["brand"], "#e91e8c")
        self.assertEqual(colors["dark"], "#2a0f1f")
        self.assertEqual(colors["light"], "#ffffff")

    def test_site_block_swatches_have_no_theme_colours(self):
        from wagtail import blocks as wb
        from prblm_builder.views import _settings_meta
        from prblm_builder.mixins import BuilderSettingsMixin

        class Own(BuilderSettingsMixin, wb.StructBlock):
            background = wb.ChoiceBlock(choices=[("light", "Light"), ("dark", "Dark")], default="light")

            class Meta:
                template = "testapp/blocks/banner.html"
                builder_settings = ["background"]

        sb = wb.StreamBlock([("own", Own())])
        meta = _settings_meta(sb, RequestFactory().get("/"))["own"]
        self.assertEqual(meta["names"], ["background"])
        self.assertEqual(set(meta["swatches"]["background"].values()), {""})   # no theme colours


@override_settings(STORAGES=STORAGES)
class CopyPasteTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("cp", "cp@example.com", "pw"))

    def test_paste_after_a_reload_copies_the_saved_draft(self):
        src = StandardPage(title="Src", slug="src-" + uuid.uuid4().hex[:5])
        src.body = json.dumps([{"type": "banner", "id": "b1",
                                "value": {"title": "Original", "tone": "loud", "show_border": False}}])
        Page.objects.get(depth=2).add_child(instance=src)
        url = reverse("prblm_builder:new_section") + f"?model=testapp.StandardPage&source_page={src.pk}&source=b1"
        data = self.client.get(url).json()
        self.assertEqual(data["type"], "banner")
        self.assertEqual((data["state"]["title"], data["state"]["tone"]), ("Original", ["loud"]))
        self.assertIsNone(data["seeded"])                          # real content, not demo
        self.assertEqual(self.client.get(url.replace("source=b1", "source=gone")).status_code, 404)

    def test_builder_js_has_copy_paste_and_menu(self):
        js = builder_js()
        for needle in ('data-act="copy"', '"paste-above"', "contextmenu", "prblm-builder:clip"):
            self.assertIn(needle, js)


@override_settings(STORAGES=STORAGES)
class DraftNotLiveTests(TestCase):
    """The builder shows the latest draft (like Wagtail's editor), not the published page."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("dr", "dr@example.com", "pw"))
        self.page = StandardPage(title="D", slug="d-" + uuid.uuid4().hex[:5])
        self.page.body = json.dumps([{"type": "heading", "value": "Published heading", "id": "p1"}])
        Page.objects.get(depth=2).add_child(instance=self.page)
        self.page.save_revision().publish()
        draft = StandardPage.objects.get(pk=self.page.pk)
        draft.body = json.dumps([{"type": "heading", "value": "Draft heading", "id": "p1"},
                                 {"type": "banner", "id": "d2",
                                  "value": {"title": "Draft only", "tone": "loud", "show_border": False}}])
        draft.save_revision()                                   # saved, not published

    def test_editor_holds_the_draft_sections(self):
        r = self.client.get(editor_url(self.page.id))
        self.assertContains(r, "Draft heading")
        self.assertContains(r, "Draft only")

    def test_paste_copies_the_draft(self):
        url = (reverse("prblm_builder:new_section")
               + f"?page={self.page.id}&source_page={self.page.id}&source=d2")
        self.assertEqual(self.client.get(url).json()["state"]["title"], "Draft only")

    def test_published_page_unchanged(self):
        self.assertIn("Published heading", self.client.get(self.page.url).content.decode())


class SpacingBandTests(TestCase):
    def test_padding_bands(self):
        self.assertIn("pad: pad", (STATIC / "frames.js").read_text())
        js = (STATIC / "builder.js").read_text()
        self.assertIn('band(sec, "pad"', js)
        self.assertIn("function updateFillHint", js)
        self.assertIn(".pb-space-pad", (STATIC / "builder.css").read_text())


class OverlapTests(TestCase):
    def test_setting_and_per_site_profile(self):
        self.assertTrue(cfg.canvas_overlap())
        landing = Site.objects.create(hostname="landing.example.com", root_page=Page.objects.get(depth=2))
        with override_settings(PRBLM_BUILDER_PREVIEW_SITES={"landing.*": {"canvas_overlap": False}}):
            self.assertFalse(sites.config(site=landing)["canvas_overlap"])
            self.assertTrue(sites.config(site=Site.objects.get(is_default_site=True))["canvas_overlap"])
        with override_settings(PRBLM_BUILDER_CANVAS_OVERLAP=False):
            self.assertFalse(sites.config(site=landing)["canvas_overlap"])

    def test_canvas_wiring(self):
        frames = (STATIC / "frames.js").read_text()
        for needle in ("function edgeMargins", "function pokes", "function overlayHeader", "function measureFrame"):
            self.assertIn(needle, frames)
        js = (STATIC / "builder.js").read_text()
        self.assertIn("CFG.canvasOverlap !== false", js)
        self.assertIn("p.overlay", js)
        css = (STATIC / "builder.css").read_text()
        self.assertIn(".pb-sec.pb-pokes-down", css)

    def test_builder_gets_the_setting(self):
        from tests.testapp.models import StandardPage
        page = Page.objects.get(depth=2).add_child(instance=StandardPage(title="O", slug="o9", body="[]"))
        self.client.force_login(get_user_model().objects.create_superuser("ov", "ov@example.com", "pw"))
        url = editor_url(page.pk)
        self.assertIs(config(self.client.get(url))["canvasOverlap"], True)
        with override_settings(PRBLM_BUILDER_CANVAS_OVERLAP=False):
            self.assertIs(config(self.client.get(url))["canvasOverlap"], False)


class CanvasCleanupTests(TestCase):
    def test_no_refresh_of_existing_sections(self):
        """Sections already on a page may hold real content: nothing refills them."""
        js = (STATIC / "builder.js").read_text()
        self.assertNotIn('data-act="refresh"', js)
        from tests.testapp.models import StandardPage
        page = Page.objects.get(depth=2).add_child(instance=StandardPage(title="R", slug="r9", body="[]"))
        self.client.force_login(get_user_model().objects.create_superuser("rf", "rf@example.com", "pw"))
        html = self.client.get(editor_url(page.pk)).content.decode()
        self.assertNotIn("pb-refresh-all", html)

    def test_no_standalone_save(self):
        from django.urls import NoReverseMatch
        for name in ("prblm_builder:save", "prblm_builder:page_preview"):
            with self.assertRaises(NoReverseMatch):
                reverse(name, args=[1])

    def test_canvas_calls_only_functions_it_has(self):
        """builder.js gets measuring from frames.js as ``measureFrame`` — a leftover call
        to another name fails silently inside try/catch (sidebar thumbnails broke so)."""
        js = (STATIC / "builder.js").read_text()
        self.assertIsNone(re.search(r"[^.\w]measure\(", js))
        self.assertIn("measureFrame(f, false)", js)            # thumbnails

    def test_library_back_button(self):
        self.client.force_login(get_user_model().objects.create_superuser("bb", "bb@example.com", "pw"))
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn('class="pb-back" href="%s"' % reverse("wagtailadmin_home"), html)
        self.assertIn('<path d="M15 18l-6-6 6-6"/>', html)


@override_settings(STORAGES=STORAGES)
class CanvasShowsFullTextTests(TestCase):
    """A new section on the canvas shows exactly what will be saved; only the Block library
    and thumbnails (``&trim=1``) shorten long text."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("ft", "ft@example.com", "pw"))
        from tests.testapp.models import StandardPage
        self.words = " ".join(f"word{i}" for i in range(200))
        Page.objects.get(depth=2).add_child(instance=StandardPage(
            title="Long", slug="long", body=json.dumps([
                {"type": "rich_text", "value": f"<p>{self.words}</p>", "id": "rt1"}])))
        __import__("prblm_builder.demo").demo.reset_caches()    # the real-content index is cached briefly

    def get(self, extra=""):
        url = reverse("prblm_builder:preview") + "?model=testapp.StandardPage&block=rich_text&demo=1" + extra
        return self.client.get(url).content.decode()

    def test_canvas_preview_is_not_trimmed(self):
        self.assertIn("word199", self.get())

    def test_thumbnail_preview_is_trimmed(self):
        html = self.get("&trim=1")
        self.assertIn("word0", html)
        self.assertNotIn("word199", html)

    def test_thumbnails_and_library_ask_for_trimmed_previews(self):
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent / "prblm_builder" / "templates" / "prblm_builder"
        self.assertIn("&trim=1", (root / "layout_panel.html").read_text())
        # The Block library's card URLs are built in the view (model + field + block).
        self.assertIn("&demo=1&trim=1", (root.parent.parent / "views.py").read_text())


class ChromeHeightWiringTests(TestCase):
    def test_header_frame_measures_visible_content(self):
        from pathlib import Path
        static = Path(__file__).resolve().parent.parent / "prblm_builder" / "static" / "prblm_builder"
        self.assertIn("function measure(d, chrome)", (static / "frames.js").read_text())
        js = (static / "builder.js").read_text()
        self.assertIn("window.prblmFrames.measure", js)
        self.assertNotIn("el.offsetHeight) || d.documentElement.scrollHeight", js)


class CanvasWiringTests(TestCase):
    def test_canvas_js(self):
        js = (STATIC / "builder.js").read_text()
        self.assertIn("dragOrder", js)                             # A3: drop in place isn't a change
        self.assertIn("CANVAS_H", js)                              # A5: vh viewport
        self.assertIn("pb-chrome-empty", js)                       # A6
        self.assertIn("d.fonts.ready", js)                         # A7
        frames = (STATIC / "frames.js").read_text()
        self.assertIn('cs.position === "fixed"', frames)           # A4a
        self.assertIn("data-prblm-start", frames)                  # B2 markers

    def test_two_column_breakpoint(self):
        self.assertIn("max-width: 719px", (STATIC / "form-columns.css").read_text())


class FrameWiringTests(TestCase):
    def test_margin_merging(self):
        frames = (STATIC / "frames.js").read_text()
        self.assertIn("function edgeMargin", frames)
        self.assertIn("collapse: collapse", frames)
        js = (STATIC / "builder.js").read_text()
        self.assertIn("function applyGaps", js)
        self.assertIn("Math.min(p.mb, m.mt)", js)

    def test_release_workflow(self):
        wf = (ROOT / ".github" / "workflows" / "release.yml").read_text()
        self.assertIn('tags: ["v*"]', wf)
        self.assertIn("gh release upload", wf)
