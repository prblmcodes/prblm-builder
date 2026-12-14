"""0.11: from testing 0.10 on three sites — demo content that keeps empty fields, links
without a dropdown, Wagtail's ImageBlock, get_preview_value(), ListBlock defaults, chooser
lists, tables; arranged sections validated on save; incomplete blocks marked in the
palette; Layout tab not handed down to child page types; errors logged; unique
placeholder titles."""
import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase
from django.urls import reverse
from wagtail import blocks
from wagtail.admin.panels import FieldPanel, ObjectList, TabbedInterface
from wagtail.contrib.table_block.blocks import TableBlock
from wagtail.images.blocks import ImageBlock
from wagtail.models import Page

from prblm_builder import demo, integration, panels, previews, views
from prblm_builder.panels import LayoutBuilderPanel
from tests.testapp.models import StandardPage


class OneDestinationLink(blocks.StructBlock):
    """A link with separate destination fields and no "link type" dropdown (exactly one
    must be filled in)."""
    text = blocks.CharBlock()
    page = blocks.PageChooserBlock(required=False)
    url = blocks.URLBlock(required=False)
    relative = blocks.CharBlock(required=False)

    def clean(self, value):
        value = super().clean(value)
        filled = [n for n in ("page", "url", "relative") if value.get(n)]
        if len(filled) != 1:
            raise blocks.StructBlockValidationError(
                block_errors={"page": ValidationError("Fill in exactly one destination.")})
        return value


class CTA(blocks.StructBlock):
    heading = blocks.CharBlock()
    button = OneDestinationLink()


class Stat(blocks.StructBlock):
    prefix = blocks.CharBlock(required=False, max_length=3, label="Before the number")
    number = blocks.CharBlock()
    suffix = blocks.CharBlock(required=False, max_length=3, label="After the number")


class KeyStats(blocks.StructBlock):
    heading = blocks.CharBlock()
    stats = blocks.ListBlock(Stat())

    def get_preview_value(self):
        return self.normalize({"heading": "Key numbers",
                               "stats": [{"prefix": "", "number": "40", "suffix": ""},
                                         {"prefix": "", "number": "72", "suffix": "%"}]})


class TagChooserBlock(blocks.ChooserBlock):
    """A chooser of some model (like a snippet chooser), without the snippet admin."""

    @property
    def target_model(self):
        from taggit.models import Tag
        return Tag

    @property
    def widget(self):
        from django import forms
        return forms.Select()


class DemoContentTests(TestCase):
    def setUp(self):
        demo.reset_caches()
        self.home = Page.objects.get(depth=2)
        self.page = self.home.add_child(instance=StandardPage(title="Services", slug="services"))

    # -- empty means empty ---------------------------------------------------------
    def test_preview_value_fields_used_as_given_even_empty(self):
        block = blocks.StructBlock([("title", blocks.CharBlock()),
                                    ("subtitle", blocks.CharBlock(required=False))],
                                   preview_value={"title": "Hello", "subtitle": ""})
        value, _page = demo.build(block, "intro")
        self.assertEqual(value["subtitle"], "")
        self.assertEqual(value["title"], "Hello")

    def test_left_out_fields_are_still_filled(self):
        block = blocks.StructBlock([("title", blocks.CharBlock()),
                                    ("subtitle", blocks.CharBlock(required=False))],
                                   preview_value={"title": "Hello"})
        value, _page = demo.build(block, "intro")
        self.assertTrue(value["subtitle"])

    def test_empty_optional_fields_of_real_content_stay_empty(self):
        block = blocks.StructBlock([("title", blocks.CharBlock()),
                                    ("subtitle", blocks.CharBlock(required=False))])
        real = block.normalize({"title": "Real title", "subtitle": ""})
        with mock.patch.object(demo, "real_instance", return_value=(real, self.page)):
            value, page = demo.build(block, "intro")
        self.assertEqual((value["title"], value["subtitle"]), ("Real title", ""))
        self.assertEqual(page, self.page)

    def test_get_preview_value_override_is_used(self):
        value, _page = demo.build(KeyStats(), "key_stats")
        self.assertEqual([(s["prefix"], s["number"], s["suffix"]) for s in value["stats"]],
                         [("", "40", ""), ("", "72", "%")])

    def test_callable_preview_value(self):
        block = blocks.StructBlock([("title", blocks.CharBlock())],
                                   preview_value=lambda: {"title": "From a callable"})
        self.assertEqual(demo.build(block, "intro")[0]["title"], "From a callable")

    # -- links without a dropdown ----------------------------------------------------
    def test_link_without_dropdown_keeps_one_destination_from_preview(self):
        block = CTA(preview_value={"heading": "Talk to us",
                                   "button": {"text": "Contact", "page": None, "url": "",
                                              "relative": "/contact/"}})
        value, _page = demo.build(block, "cta")
        self.assertIsNone(demo.problem(block, value))
        self.assertEqual(value["button"]["relative"], "/contact/")
        self.assertIsNone(value["button"]["page"])
        self.assertEqual(value["button"]["url"], "")

    def test_link_without_dropdown_generates_one_destination(self):
        block = CTA()
        value, _page = demo.build(block, "cta")
        self.assertIsNone(demo.problem(block, value))
        self.assertEqual(value["button"]["page"].specific, self.page)
        self.assertEqual((value["button"]["url"], value["button"]["relative"]), ("", ""))

    def test_link_detection(self):
        self.assertEqual(sorted(demo._bare_link_fields(OneDestinationLink())), ["page", "relative", "url"])
        card = blocks.StructBlock([("name", blocks.CharBlock()), ("url", blocks.URLBlock(required=False)),
                                   ("email", blocks.EmailBlock(required=False))])
        self.assertEqual(demo._bare_link_fields(card), [])           # no page / document chooser

    # -- Wagtail's ImageBlock ------------------------------------------------------
    def test_image_block_generated_with_alt_text_and_kept_by_trimming(self):
        block = blocks.StructBlock([("title", blocks.CharBlock()), ("photo", ImageBlock())])
        value, _page = demo.build(block, "media_text")
        self.assertIsNotNone(value["photo"])
        self.assertTrue(value["photo"].contextual_alt_text)
        self.assertIsNone(demo.problem(block, value))
        trimmed = previews.trim_for_demo(block, value)
        self.assertEqual(trimmed["photo"].pk, value["photo"].pk)

    def test_image_block_real_image_is_reused(self):
        block = blocks.StructBlock([("title", blocks.CharBlock()), ("photo", ImageBlock())])
        other = demo.placeholder_image("square")
        real = block.normalize({"title": "Case study",
                                "photo": {"image": other, "alt_text": "Our team", "decorative": False}})
        with mock.patch.object(demo, "real_instance", return_value=(real, self.page)):
            value, _page = demo.build(block, "media_text")
        self.assertEqual(value["photo"].pk, other.pk)
        self.assertEqual(value["photo"].contextual_alt_text, "Our team")

    # -- lists -----------------------------------------------------------------------
    def test_list_default_empty_is_respected(self):
        block = blocks.StructBlock([("title", blocks.CharBlock()),
                                    ("items", blocks.ListBlock(blocks.CharBlock(), default=[]))])
        self.assertEqual(list(demo.build(block, "x")[0]["items"]), [])

    def test_list_without_default_gets_items(self):
        block = blocks.StructBlock([("title", blocks.CharBlock()),
                                    ("items", blocks.ListBlock(blocks.CharBlock()))])
        self.assertEqual(len(demo.build(block, "x")[0]["items"]), 3)

    def test_chooser_list_has_no_empty_or_repeated_picks(self):
        from taggit.models import Tag
        block = blocks.StructBlock([("title", blocks.CharBlock()),
                                    ("tags", blocks.ListBlock(TagChooserBlock()))])
        value, _page = demo.build(block, "testimonials")
        self.assertEqual(list(value["tags"]), [])
        demo.reset_caches()
        one = Tag.objects.create(name="One", slug="one")
        value, _page = demo.build(block, "testimonials")
        self.assertEqual([t.pk for t in value["tags"]], [one.pk])
        Tag.objects.create(name="Two", slug="two")
        Tag.objects.create(name="Three", slug="three")
        Tag.objects.create(name="Four", slug="four")
        value, _page = demo.build(block, "testimonials")
        self.assertEqual(len({t.pk for t in value["tags"]}), 3)

    # -- tables -----------------------------------------------------------------------
    def test_table_block_gets_a_small_table(self):
        block = blocks.StructBlock([("title", blocks.CharBlock()), ("table", TableBlock())])
        value, _page = demo.build(block, "table_section")
        data = value["table"]["data"]
        self.assertEqual(len(data), 4)
        self.assertEqual(data[0], ["Column 1", "Column 2", "Column 3"])
        self.assertTrue(value["table"]["first_row_is_table_header"])
        self.assertIsNone(demo.problem(block, value))


class PaletteTests(TestCase):
    def setUp(self):
        demo.reset_caches()

    def test_block_that_cant_be_completed_is_marked(self):
        from taggit.models import Tag
        block = blocks.StructBlock([("title", blocks.CharBlock()), ("tag", TagChooserBlock())])
        self.assertIn("tag", views._new_section_problem("testimonials", block))
        Tag.objects.create(name="One", slug="one")
        demo.reset_caches()
        self.assertEqual(views._new_section_problem("testimonials", block), "")

    def test_palette_card_shows_the_note(self):
        user = get_user_model().objects.create_superuser("p11", "p11@example.com", "pw")
        self.client.force_login(user)
        url = reverse("prblm_builder:builder_new") + "?model=testapp.StandardPage&embed=1"
        with mock.patch.object(views, "_new_section_problem",
                               side_effect=lambda n, b: "x: This field is required" if n == "heading" else ""):
            html = self.client.get(url).content.decode()
        self.assertEqual(html.count("pb-pitem--incomplete"), 1)
        self.assertIn("Needs your content before publishing", html)


class SaveValidationTests(TestCase):
    """Sections arranged in the Layout tab are validated before they're saved."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("s11", "s11@example.com", "pw"))
        self.home = Page.objects.get(depth=2)
        self.add_url = reverse("wagtailadmin_pages:add", args=["testapp", "standardpage", self.home.pk])

    def _post(self, slug, **extra):
        layout = [{"type": "rich_text", "id": "n1", "new": True}, {"type": "heading", "id": "n2", "new": True}]
        data = {"title": "Validated", "slug": slug, "body-count": "0",
                "_pb_layout": json.dumps(layout), "_pb_initial": "[]", **extra}
        real = previews.demo_value

        def fake(block, name="", prefer_real=True):     # a heading the plugin couldn't fill in
            return "" if name == "heading" else real(block, name, prefer_real)
        with mock.patch.object(previews, "demo_value", side_effect=fake):
            return self.client.post(self.add_url, data)

    def test_publish_with_invalid_new_section_is_refused(self):
        r = self._post("v-pub", **{"action-publish": "action-publish"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Section 2 (Heading)")
        if hasattr(blocks.StreamBlock, "clean_deferred"):
            self.assertContains(r, "Save a draft, then complete it on the Content tab")
        self.assertContains(r, 'id="pb-restore"')
        self.assertFalse(StandardPage.objects.filter(slug="v-pub").exists())

    def test_draft_waits_for_required_fields_like_wagtail(self):
        if not hasattr(blocks.StreamBlock, "clean_deferred"):
            self.skipTest("Wagtail 7.0 checks required block fields in drafts too")
        r = self._post("v-draft")
        self.assertEqual(r.status_code, 302)
        page = StandardPage.objects.get(slug="v-draft")
        body = page.get_latest_revision_as_object().body
        self.assertEqual([b.block_type for b in body], ["rich_text", "heading"])

    def test_valid_sections_save(self):
        layout = [{"type": "heading", "id": "n1", "new": True}]
        r = self.client.post(self.add_url, {"title": "Fine", "slug": "fine", "body-count": "0",
                                            "_pb_layout": json.dumps(layout), "_pb_initial": "[]",
                                            "action-publish": "action-publish"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(StandardPage.objects.get(slug="fine").live)


class InheritanceTests(TestCase):
    """A Layout tab the plugin made for a parent page type isn't handed down to its
    child types (which would lose their own fields)."""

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
        return [getattr(p, "field_name", None) for p in content.children]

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
        self.assertEqual([t.heading for t in Child.edit_handler.children], ["Layout", "Content"])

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


class SmallFixesTests(TestCase):
    def test_placeholder_title_is_unused(self):
        home = Page.objects.get(depth=2)
        self.assertEqual(panels.placeholder_title(), "Untitled page 1")
        home.add_child(instance=StandardPage(title="Untitled page 4", slug="first"))
        home.add_child(instance=StandardPage(title="Renamed", slug="untitled-page-7"))
        self.assertEqual(panels.placeholder_title(), "Untitled page 8")

    def test_render_errors_are_logged_and_named(self):
        class Broken(blocks.CharBlock):
            def render(self, value, context=None):
                raise ValueError("template is missing")
        request = RequestFactory().get("/")
        with self.assertLogs("prblm_builder", "WARNING"):
            html = views._render_block_safe(Broken(), "x", request)
        self.assertIn("ValueError: template is missing", html)
