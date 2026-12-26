"""The page editor's Content tab: the builder joins Wagtail's editor, edits its form, saves with it."""
import json
import uuid
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from wagtail import blocks
from wagtail.admin.panels import FieldPanel, ObjectList, TabbedInterface
from wagtail.models import Page

from prblm_builder import demo, integration, registry
from prblm_builder.panels import LayoutBuilderPanel
from tests.helpers import builder_js, config, editor_url, section_post, seed
from tests.testapp.models import StandardPage


STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

def home():
    return Page.objects.get(depth=2)

STATIC = Path(__file__).resolve().parent.parent / "prblm_builder" / "static" / "prblm_builder"


@override_settings(STORAGES=STORAGES)
class ContentTabTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("lf", "lf@example.com", "pw"))

    def test_content_is_the_first_tab_and_holds_the_builder(self):
        from prblm_builder.panels import LayoutBuilderPanel
        for model in registry.enabled_page_models():
            with self.subTest(model=model.__name__):
                tabs = model.get_edit_handler().children
                headings = [getattr(c, "heading", "") for c in tabs]
                self.assertEqual(headings[0], "Content")
                self.assertNotIn("Layout", headings)
                self.assertEqual(headings.count("Content"), 1)
                self.assertIsInstance(tabs[0].children[0], LayoutBuilderPanel)

    def test_edit_and_create_views_show_the_builder_and_its_page_fields(self):
        page = Page.objects.get(depth=2).add_child(
            instance=StandardPage(title="LF", slug="lf-" + uuid.uuid4().hex[:5]))
        for url in (reverse("wagtailadmin_pages:edit", args=[page.id]),
                    reverse("wagtailadmin_pages:add", args=["testapp", "standardpage", page.get_parent().id])):
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertNotIn('id="tab-label-layout"', html)
                self.assertIn('id="tab-label-content"', html)
                # The title is in the sidebar's "Page" tab; the StreamField in the section
                # editor — both inside the builder.
                root = html.index('class="pb-root"')
                self.assertLess(root, html.index('id="pb-tab-page"'))
                self.assertLess(html.index('id="pb-tab-page"'), html.index('name="title"'))
                self.assertLess(html.index('id="pb-edit"'), html.index('id="body" data-block'))

    def test_section_editor_is_a_dialog_with_content_and_settings_tabs(self):
        page = Page.objects.get(depth=2).add_child(
            instance=StandardPage(title="Dlg", slug="dlg-" + uuid.uuid4().hex[:5]))
        html = self.client.get(reverse("wagtailadmin_pages:edit", args=[page.id])).content.decode()
        dialog = html[html.index('class="pb-modal"'):html.index('class="pb-toast"')]
        self.assertIn('role="dialog"', dialog)
        self.assertIn('aria-modal="true"', dialog)
        self.assertIn('data-pb-backdrop', dialog)                    # a click on the dimmed page closes it
        self.assertIn('data-edit-tab="content"', dialog)
        self.assertIn('data-edit-tab="settings"', dialog)
        self.assertIn('>Done<', dialog)
        self.assertNotIn("data-pb-back ", html)                       # the sidebar editor's Back is gone
        # The dialog stays inside the edit form, so its fields save with the page.
        form = html.rindex("<form", 0, html.index('class="pb-root"'))   # the edit form around the builder
        self.assertGreater(html.index("</form>", form), html.index('id="body" data-block'))


class EditorSetupTests(TestCase):
    """How the builder joins page types' editors (see integration.enable_model)."""

    def setUp(self):
        # The stand-in page types below aren't Django models: name their StreamField.
        patcher = mock.patch("prblm_builder.registry.target_field_name", return_value="body")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_1x_layout_tab_is_merged_into_content(self):
        class Old:
            edit_handler = TabbedInterface([
                ObjectList([LayoutBuilderPanel(), FieldPanel("theme")], heading="Layout"),
                ObjectList([FieldPanel("title"), FieldPanel("body")], heading="Content"),
                ObjectList([FieldPanel("slug")], heading="Promote"),
            ])
        integration.enable_model(Old)
        tabs = Old.edit_handler.children
        self.assertEqual([t.heading for t in tabs], ["Content", "Promote"])
        builder, *rest = tabs[0].children
        self.assertEqual([p.field_name for p in builder.children], ["title", "body"])
        self.assertEqual([p.field_name for p in rest], ["theme"])     # kept, with the builder

    def test_a_2x_editor_set_up_by_hand_is_left_alone(self):
        own = TabbedInterface([ObjectList([LayoutBuilderPanel([FieldPanel("title"), FieldPanel("body")])],
                                          heading="Build")])

        class Own:
            edit_handler = own
        integration.enable_model(Own)
        self.assertIs(Own.edit_handler, own)


class InheritanceTests(TestCase):
    """An editor the plugin made for a parent page type isn't handed down to its child
    types (which would lose their own fields)."""

    def setUp(self):
        # The stand-in page types below aren't Django models: name their StreamField.
        patcher = mock.patch("prblm_builder.registry.target_field_name", return_value="body")
        patcher.start()
        self.addCleanup(patcher.stop)

    def _models(self, parent_handler=None):
        class Parent:
            content_panels = [FieldPanel("title"), FieldPanel("body")]
            promote_panels = []
            settings_panels = []
        if parent_handler is not None:
            Parent.edit_handler = parent_handler

        class Child(Parent):
            content_panels = Parent.content_panels + [FieldPanel("author")]
        return Parent, Child

    @staticmethod
    def _fields(model):
        content = [t for t in model.edit_handler.children if t.heading == "Content"][0]
        builder = content.children[0]                  # the builder holds the tab's panels
        return [getattr(p, "field_name", None) for p in builder.children]

    def test_child_gets_its_own_editor(self):
        Parent, Child = self._models()
        integration.enable_model(Parent)
        integration.enable_model(Child)
        self.assertIsNot(Child.edit_handler, Parent.edit_handler)
        self.assertEqual(self._fields(Child), ["title", "body", "author"])
        self.assertEqual(self._fields(Parent), ["title", "body"])
        self.assertIsInstance(Child.edit_handler.children[0].children[0], LayoutBuilderPanel)

    def test_child_keeps_a_parents_own_editor_like_wagtail(self):
        own = TabbedInterface([ObjectList([FieldPanel("title")], heading="Content")])
        Parent, Child = self._models(own)
        integration.enable_model(Parent)
        integration.enable_model(Child)
        self.assertIsNot(Child.edit_handler, Parent.edit_handler)
        # The builder joins the parent's own first tab (the field wasn't in any tab).
        self.assertEqual([t.heading for t in Child.edit_handler.children], ["Content"])
        self.assertEqual(Child.edit_handler.children[0].children[0].children[0].field_name, "title")

    def test_enabling_twice_changes_nothing(self):
        Parent, _child = self._models()
        integration.enable_model(Parent)
        handler = Parent.edit_handler
        integration.enable_model(Parent)
        self.assertIs(Parent.edit_handler, handler)

    def test_failures_are_logged(self):
        with mock.patch.object(integration, "enable_model", side_effect=RuntimeError("boom")), \
                mock.patch("prblm_builder.registry.enabled_page_models", return_value=[StandardPage]), \
                self.assertLogs("prblm_builder", "ERROR") as logs:
            integration.autoenable()
        self.assertIn("StandardPage", logs.output[0])


@override_settings(STORAGES=STORAGES)
class EditorWiringTests(TestCase):
    """The builder itself runs in the browser (checked with Playwright); these guard the wiring."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("ts", "ts@example.com", "pw"))
        self.page = Page.objects.get(depth=2).add_child(
            instance=StandardPage(title="TS", slug="ts-" + uuid.uuid4().hex[:5]))

    def test_builder_knows_the_stream_field(self):
        r = self.client.get(editor_url(self.page.id))
        self.assertEqual(config(r)["field"], "body")
        # The hook that finds Wagtail's StreamField object (loads before the StreamField is built).
        self.assertContains(r, "prblm_builder/stream-hook.js")

    def test_builder_js_drives_wagtails_streamfield(self):
        js = builder_js()
        for needle in ("stream.insert(", "stream.moveBlock(", "stream.deleteBlock(", "__prblmStreams"):
            self.assertIn(needle, js)
        self.assertNotIn("_pb_layout", js)                        # no separate layout field


class EditorHintTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("v10", "v10@example.com", "pw"))
        body = json.dumps([{"type": "heading", "value": "Hi", "id": str(uuid.uuid4())}])
        self.page = Page.objects.get(depth=2).add_child(instance=StandardPage(title="T", slug="t10", body=body))

    def test_no_second_tab_to_keep_in_sync(self):
        html = self.client.get(reverse("wagtailadmin_pages:edit", args=[self.page.pk])).content.decode()
        for gone in ("prblm-publish-ask", '"prblm-builder:tab"', "prblm-tab-cover", "function formSig"):
            self.assertNotIn(gone, html)

    def test_fill_hint_on_saved_pages_only(self):
        html = self.client.get(editor_url(self.page.pk)).content.decode()
        self.assertIn('id="pb-fill-hint"', html)
        html = self.client.get(reverse("wagtailadmin_pages:add", args=["testapp", "standardpage", self.page.get_parent().pk])).content.decode()
        self.assertIn('id="pb-canvas"', html)
        self.assertNotIn('id="pb-fill-hint"', html)


class SidebarTabTests(TestCase):
    def test_sidebar_always_opens_on_sections(self):
        self.assertNotIn('"prblm-builder:tab"', builder_js())


class CantConnectTests(TestCase):
    """If the builder can't find Wagtail's StreamField it says so, and shows Wagtail's own
    StreamField editor instead (nothing is lost: the form is Wagtail's)."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("v1", "v1@example.com", "pw"))
        body = json.dumps([{"type": "heading", "value": "Hi", "id": str(uuid.uuid4())}])
        self.page = Page.objects.get(depth=2).add_child(instance=StandardPage(title="T", slug="t1", body=body))

    def test_alert_is_there_and_hidden(self):
        html = self.client.get(reverse("wagtailadmin_pages:edit", args=[self.page.pk])).content.decode()
        self.assertRegex(html, r'class="pb-alert"[^>]*hidden')

    def test_builder_falls_back_to_wagtails_editor(self):
        js = (STATIC / "builder.js").read_text()
        self.assertIn('root.closest("form")', js)
        self.assertIn('classList.add("pb-native")', js)


@override_settings(STORAGES=STORAGES)
class SaveFlowTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("sf", "sf@example.com", "pw"))
        self.home = Page.objects.get(depth=2)
        self.add_url = reverse("wagtailadmin_pages:add", args=["testapp", "standardpage", self.home.pk])

    def test_new_page_is_built_right_away(self):
        r = self.client.get(self.add_url)
        self.assertContains(r, 'id="pb-canvas"')
        for gone in ("prblm-save-banner", "data-placeholder-title", 'id="pb-restore"'):
            self.assertNotContains(r, gone)

    def _post(self, title):
        seeded = {"n1": {"hash": "h1", "fields": {}}}
        data = {"title": title, "slug": "built" if title else "", "body-count": "1",
                "_pb_seeded": json.dumps(seeded), "_pb_copies": json.dumps({"n2": "n1"}),
                **section_post("body", 0, "heading", {}, "n1")}
        data["body-0-value"] = "KEPT HEADING"
        return self.client.post(self.add_url, data), seeded

    def test_failed_save_keeps_the_sections(self):
        r, seeded = self._post(title="")
        self.assertEqual(r.status_code, 200)                 # re-shown with errors
        self.assertContains(r, "KEPT HEADING")               # Wagtail's form keeps them
        self.assertEqual(json.loads(r.context["restore_seeded"]), seeded)
        self.assertEqual(json.loads(r.context["restore_copies"]), {"n2": "n1"})

    def test_save_creates_the_sections(self):
        r, _seeded = self._post(title="Built")
        self.assertEqual(r.status_code, 302)
        body = StandardPage.objects.get(slug="built").get_latest_revision_as_object().body
        self.assertEqual([(b.block_type, b.value) for b in body], [("heading", "KEPT HEADING")])

    def test_builder_js_tells_wagtail_about_changes(self):
        js = builder_js()
        self.assertIn('new Event("change"', js)            # unsaved-changes warning, auto-save
        self.assertIn('"_pb_seeded"', js)


class SaveValidationTests(TestCase):
    """New sections are ordinary StreamField data: Wagtail validates them on save, and the
    record of which ones hold demo content survives a refused save."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("s11", "s11@example.com", "pw"))
        self.home = Page.objects.get(depth=2)
        self.add_url = reverse("wagtailadmin_pages:add", args=["testapp", "standardpage", self.home.pk])

    def _post(self, slug, heading, **extra):
        block = StandardPage.body.field.stream_block.child_blocks["heading"]
        seeded = {"n1": demo.seeded_info(block, block.get_prep_value(heading))}
        data = {"title": "Validated", "slug": slug, "body-count": "1",
                "body-0-type": "heading", "body-0-deleted": "", "body-0-order": "0",
                "body-0-id": "n1", "body-0-value": heading, "_pb_seeded": json.dumps(seeded), **extra}
        return self.client.post(self.add_url, data), seeded

    def test_publish_with_invalid_new_section_is_refused(self):
        r, seeded = self._post("v-pub", "", **{"action-publish": "action-publish"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(StandardPage.objects.filter(slug="v-pub").exists())
        self.assertEqual(json.loads(r.context["restore_seeded"]), seeded)

    def test_draft_waits_for_required_fields_like_wagtail(self):
        if not hasattr(blocks.StreamBlock, "clean_deferred"):
            self.skipTest("Wagtail 7.0 checks required block fields in drafts too")
        r, _seeded = self._post("v-draft", "")
        self.assertEqual(r.status_code, 302)
        page = StandardPage.objects.get(slug="v-draft")
        self.assertEqual([b.block_type for b in page.get_latest_revision_as_object().body], ["heading"])

    def test_valid_sections_save_and_are_recorded_as_demo_content(self):
        r, seeded = self._post("fine", "A heading", **{"action-publish": "action-publish"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(StandardPage.objects.get(slug="fine").live)
        self.assertEqual(demo.seeded_record("n1")[0], seeded["n1"]["hash"])


@override_settings(STORAGES=STORAGES)
class CopyRecordTests(TestCase):
    """A duplicated / pasted section that still holds untouched demo content is recorded
    as demo content too, when the page is saved."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("cr", "cr@example.com", "pw"))
        self.sb = StandardPage.body.field.stream_block
        self.src = seed(self.sb, "heading", "src")[0]

    def save(self, slug, copy_value):
        url = reverse("wagtailadmin_pages:add", args=["testapp", "standardpage", home().pk])
        data = {"title": "C", "slug": slug, "body-count": "1",
                "_pb_copies": json.dumps({"cp": "src"}), **section_post("body", 0, "heading", {}, "cp")}
        data["body-0-value"] = copy_value
        self.assertEqual(self.client.post(url, data).status_code, 302)

    def test_untouched_copy_is_recorded(self):
        self.save("c1", self.src["value"])
        self.assertEqual(demo.seeded_record("cp"), demo.seeded_record("src"))

    def test_edited_copy_is_not(self):
        self.save("c2", "Someone's own words")
        self.assertIsNone(demo.seeded_record("cp"))


class BuilderLookTests(TestCase):
    """CSS the browser checks were made against (Playwright, light + dark, Wagtail 7.0 + 8.1)."""

    def css(self):
        from pathlib import Path
        import prblm_builder
        return (Path(prblm_builder.__file__).parent / "static" / "prblm_builder" / "builder.css").read_text()

    def test_colours_come_from_wagtails_theme(self):
        css = self.css()
        root = css[css.index(".pb-root{"):css.index("}", css.index(".pb-root{"))]
        for token in ("--pb-panel:var(--w-color-surface-page", "--pb-ink:var(--w-color-text-context",
                      "--pb-line:var(--w-color-border-furniture", "--pb-field:var(--w-color-surface-field"):
            self.assertIn(token, root)
        # The page area is the site's: its own light colours in any admin theme.
        self.assertIn(".pb-page{--pb-ink:#1f1f23", css)

    def test_search_box_does_not_overflow_the_sidebar(self):
        css = self.css()
        rule = css[css.index(".pb-root input.pb-search{"):]
        self.assertIn("box-sizing:border-box", rule[:rule.index("}")])
        self.assertIn(".pb-palette{height:100%;overflow:auto;overflow-x:hidden", css)

    def test_dialog_size(self):
        self.assertIn("width:clamp(720px,60vw,1100px)", self.css())
        self.assertIn("max-height:min(85vh,100%)", self.css())
        # Fields fill the dialog (Wagtail caps them at its 840px form width); Wagtail's
        # comment buttons sit in the label row, not beside the field (2.2).
        self.assertIn(".pb-edit .w-field__wrapper,.pb-edit .w-panel,.pb-edit .w-panel__content,.pb-edit .w-form-width{max-width:none !important}", self.css())
        self.assertNotIn("padding-inline-end:32px", self.css())
        self.assertIn(".pb-edit .w-field__comment-button{top:auto !important;bottom:calc(100% + 2px)", self.css())

    def test_page_tab_title_is_a_normal_field_and_guide_lines_are_quiet(self):
        css = self.css()
        self.assertIn(".pb-pagetab .w-panel.title .w-field__input input", css)
        self.assertIn(".pb-edit .w-panel--nested .w-panel:is(:hover,:focus-within){--guide-line-color:var(--pb-guide-strong)}", css)
        self.assertIn(".pb-edit .pb-top-child > .w-panel > .w-panel__content,", css)

    def test_dialog_can_be_moved_and_resized(self):
        """Drag the title bar, drag any edge or corner; reset by button or double-click.
        Behaviour is checked in a browser; this pins the pieces it's built from."""
        from pathlib import Path
        import prblm_builder
        static = Path(prblm_builder.__file__).parent / "static" / "prblm_builder"
        js = (static / "builder.js").read_text()
        for piece in ('["n", "e", "s", "w", "ne", "nw", "se", "sw"]', "MIN_W = 420, MIN_H = 300",
                      'editHead.addEventListener("dblclick"', 'backdrop.addEventListener("wheel"'):
            self.assertIn(piece, js)
        css = self.css()
        self.assertIn(".pb-edit.pb-placed{position:absolute", css)
        self.assertIn(".pb-root.pb-native .pb-grip{display:none}", css)
        tpl = (Path(prblm_builder.__file__).parent / "templates" / "prblm_builder" / "layout_panel.html").read_text()
        self.assertIn("data-pb-reset hidden", tpl)

    def test_page_tab_fold_arrows_and_comment_buttons_fit(self):
        # Wagtail's fold arrow sits in a gutter left of the panel, which the sidebar cuts
        # off; the comment button sits in the label row (2.2; beside the field in 2.0.1).
        css = self.css()
        self.assertIn(".pb-pagetab .w-panel__header{margin-inline-start:0 !important;transform:none !important", css)
        self.assertIn(".pb-pagetab .w-field__comment-button,.pb-edit .w-field__comment-button{", css)
        self.assertIn(".pb-pagetab .w-panel__controls,.pb-edit .w-panel__controls{margin-inline-end:0 !important}", css)


class NoBuilderNoteTests(TestCase):
    """2.1 (D2): page types without the builder say so at the top of their editor."""

    def setUp(self):
        from django.contrib.auth import get_user_model
        self.client.force_login(get_user_model().objects.create_superuser("nb", "nb@example.com", "pw"))

    def test_note_with_reason(self):
        from wagtail.models import Page

        from tests.testapp.models import RichBodyPage
        page = Page.objects.get(depth=1).add_child(instance=RichBodyPage(title="Rich", slug="rich-nb"))
        html = self.client.get(editor_url(page)).content.decode()
        self.assertIn("This page type has no sections, so it uses Wagtail's normal form.", html)
        self.assertIn("its “body” field is a rich text field, not a StreamField", html)
        self.assertIn('name="title"', html)            # the form itself is untouched

    def test_no_note_on_builder_pages(self):
        from wagtail.models import Page

        from tests.testapp.models import StandardPage
        page = Page.objects.get(depth=1).add_child(instance=StandardPage(title="Std", slug="std-nb"))
        html = self.client.get(editor_url(page)).content.decode()
        self.assertNotIn("pb-no-builder", html)
