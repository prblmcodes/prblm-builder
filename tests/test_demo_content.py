"""Demo content for new sections and the Block library (demo.build), and "Not edited yet"."""
import json
import uuid
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.test import TestCase, override_settings
from django.urls import reverse
from wagtail import blocks
from wagtail.contrib.table_block.blocks import TableBlock
from wagtail.images.blocks import ImageBlock, ImageChooserBlock
from wagtail.models import Page

from prblm_builder import demo, previews, registry
from prblm_builder.models import SeededSection
from tests.helpers import demo_value, editor_url, seed
from tests.testapp.models import StandardPage


STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

def home():
    return Page.objects.get(depth=2)

def stream():
    return registry.stream_block_for(StandardPage)[1]

class Fresh(TestCase):
    def setUp(self):
        demo.reset_caches()
        previews._DEFAULTS.clear()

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


class Fresh(TestCase):
    def setUp(self):
        demo.reset_caches()
        previews._DEFAULTS.clear()


@override_settings(STORAGES=STORAGES)
class PreviewValueTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("pv", "pv@example.com", "pw"))

    def test_explicit_preview_value_only_when_set(self):
        sb = stream()
        self.assertEqual(previews.explicit_preview_value(sb.child_blocks["promo"])["title"],
                         "Preview promo title")
        self.assertIsNone(previews.explicit_preview_value(sb.child_blocks["heading"]))

    def test_preview_value_used_for_new_sections_and_previews(self):
        sb = stream()
        seeded = seed(sb, "promo", "p1")
        self.assertEqual(seeded[0]["value"]["title"], "Preview promo title")
        r = self.client.get(reverse("prblm_builder:preview") + "?block=promo&demo=1")
        self.assertContains(r, "Preview promo title")

    def test_preview_value_beats_real_site_content(self):
        page = StandardPage(title="Real", slug="real-" + uuid.uuid4().hex[:5])
        page.body = json.dumps([{"type": "promo", "value": {"title": "Real site promo", "text": ""}, "id": "r1"}])
        Page.objects.get(depth=1).add_child(instance=page)
        __import__("prblm_builder.demo").demo.reset_caches()
        self.assertEqual(demo_value(stream().child_blocks["promo"], "promo")["title"],
                         "Preview promo title")

    def test_seeded_preview_value_counts_as_unedited(self):
        sb = stream()
        seeded = seed(sb, "promo", "p1")
        self.assertTrue(previews.is_unedited(sb.child_blocks["promo"], "promo", seeded[0]["value"]))

    def test_descriptions_in_library_and_palette(self):
        r = self.client.get(reverse("prblm_builder:demo"))
        self.assertContains(r, "A promo band with a title and text.")
        self.assertContains(r, "Big page opener")                     # built-in description
        page = Page.objects.get(depth=1).add_child(
            instance=StandardPage(title="D", slug="d-" + uuid.uuid4().hex[:5]))
        r = self.client.get(editor_url(page.id))
        self.assertContains(r, 'title="A promo band with a title and text. — Drag onto the page')


class PartialPreviewValueTests(Fresh):
    def block(self):
        class PromoHero(blocks.StructBlock):
            heading = blocks.CharBlock()
            background = ImageChooserBlock()            # required, left out of preview_value

            class Meta:
                preview_value = {"heading": "Hello"}
        b = PromoHero()
        b.set_name("promo_hero")
        return b

    @override_settings(STORAGES=STORAGES)
    def test_missing_required_field_is_filled_and_valid(self):
        b = self.block()
        value, _page = demo.build(b, "promo_hero")
        self.assertEqual(value["heading"], "Hello")       # the developer's value stays
        self.assertIsNotNone(value["background"])         # the gap is filled
        b.clean(value)                                    # and it saves

    def test_preview_value_still_wins_per_field(self):
        b = self.block()
        self.assertEqual(demo.build(b, "promo_hero")[0]["heading"], "Hello")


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


class NoSelfBorrowingTests(Fresh):
    def card_block(self):
        from tests.examples.blocks import CardBlock
        return CardBlock()

    def card(self, title, link=None):
        return {"type": "card", "id": str(uuid.uuid4()), "value": {
            "title": title, "text": "", "link": link or {"label": "Go", "link_type": "url", "url": "/x/"}}}

    def landing(self, *cards, live=True):
        from tests.examples.models import LandingPage
        page = home().add_child(instance=LandingPage(
            title="L", slug="l-" + uuid.uuid4().hex[:6], live=live, body=json.dumps(list(cards))))
        demo.reset_caches()
        return page

    def test_edited_published_content_is_borrowed(self):
        self.landing(self.card("Real card"))
        value, page = demo.real_instance("card", self.card_block())
        self.assertEqual(value["title"], "Real card")

    def test_draft_only_content_is_not_borrowed(self):
        self.landing(self.card("Draft card"), live=False)
        self.assertEqual(demo.real_instance("card", self.card_block()), (None, None))

    def test_invalid_content_is_not_borrowed(self):
        # A link label without a destination fails the built-in LinkBlock's validation.
        self.landing(self.card("Broken", {"label": "Go", "link_type": "url", "url": ""}))
        self.assertEqual(demo.real_instance("card", self.card_block()), (None, None))

    def test_seeded_unedited_section_is_not_borrowed(self):
        from tests.examples.models import LandingPage
        sb = LandingPage.body.field.stream_block
        raw = seed(sb, "card", "seed-1")
        self.landing(raw[0])
        self.assertEqual(demo.real_instance("card", self.card_block()), (None, None))
        # …until someone edits it.
        raw[0]["value"]["title"] = "Edited by a person"
        self.landing(raw[0])
        self.assertEqual(demo.real_instance("card", self.card_block())[0]["title"], "Edited by a person")

    def test_seeded_section_is_unedited_until_changed(self):
        from tests.examples.models import LandingPage
        sb = LandingPage.body.field.stream_block
        raw = seed(sb, "card", "seed-2")
        b = sb.child_blocks["card"]
        self.assertTrue(previews.is_unedited(b, "card", raw[0]["value"], section_id="seed-2"))
        changed = dict(raw[0]["value"], title="Mine")
        self.assertFalse(previews.is_unedited(b, "card", changed, section_id="seed-2"))

    def test_usage_counts_live_pages(self):
        self.landing(self.card("A"))
        self.landing(self.card("B"))
        self.landing(self.card("C"), live=False)
        self.assertEqual(len(demo.usage("card", self.card_block())), 2)


class GeneratedContentTests(Fresh):
    def test_neutral_text_from_help_or_label(self):
        b = blocks.StructBlock([
            ("line_one", blocks.CharBlock(help_text="Section Heading Line One")),
            ("intro", blocks.TextBlock()),
            ("title", blocks.CharBlock(max_length=8)),
            ("code", blocks.CharBlock(help_text="Leave empty to hide it.")),
        ])
        v = demo.build(b, "x", real=False)[0]
        self.assertEqual(v["line_one"], "Section heading line one")
        self.assertIn("one or two sentences", v["intro"])
        self.assertLessEqual(len(v["title"]), 8)
        self.assertEqual(v["code"], "Code")                # instructions aren't used as text

    def test_rich_text_length_follows_the_field(self):
        b = blocks.StructBlock([("heading", blocks.RichTextBlock()), ("body", blocks.RichTextBlock()),
                                ("summary", blocks.RichTextBlock())])
        v = demo.build(b, "x", real=False)[0]
        self.assertEqual(v["heading"].source.count("<p>"), 1)
        self.assertNotIn("Replace", v["heading"].source)   # a heading is a few words
        self.assertEqual(v["body"].source.count("<p>"), 2)
        self.assertEqual(v["summary"].source.count("<p>"), 1)

    def test_list_sizes(self):
        child = blocks.StructBlock([("title", blocks.CharBlock())])
        cases = [(blocks.ListBlock(child), 3), (blocks.ListBlock(child, min_num=1), 3),
                 (blocks.ListBlock(child, min_num=5), 5), (blocks.ListBlock(child, max_num=2), 2)]
        for lb, n in cases:
            v = demo.build(blocks.StructBlock([("items", lb)]), "x", real=False)[0]["items"]
            self.assertEqual(len(v), n)
            titles = [item["title"] for item in v]
            self.assertEqual(len(set(titles)), len(titles))   # no repeats

    def test_one_consistent_link(self):
        from prblm_builder.blocks import LinkBlock
        b = blocks.StructBlock([("button", LinkBlock())])
        link = demo.build(b, "x", real=False)[0]["button"]
        kind = link["link_type"]
        fields = {"page", "url", "anchor", "document", "email", "phone"}
        target = {"url": "url"}.get(kind, kind)
        self.assertTrue(link[target])
        self.assertFalse(any(link[f] for f in fields - {target}))
        self.assertEqual(link["label"], "Button label")

    def test_default_is_used(self):
        b = blocks.StructBlock([("align", blocks.ChoiceBlock(choices=[("l", "L"), ("c", "C")], default="c")),
                                ("count", blocks.IntegerBlock(default=7))])
        v = demo.build(b, "x", real=False)[0]
        self.assertEqual((v["align"], v["count"]), ("c", 7))

    def test_image_roles_and_shapes(self):
        wide = {"w": 1600, "h": 900, "vector": False, "alpha": False}
        logo_png = {"w": 1600, "h": 900, "vector": False, "alpha": True}
        svg = {"w": 100, "h": 100, "vector": True, "alpha": False}
        self.assertTrue(demo._fits(wide, "wide"))
        self.assertFalse(demo._fits(svg, "wide"))
        self.assertFalse(demo._fits(logo_png, "wide"))       # transparent: not a banner
        self.assertTrue(demo._fits(svg, "square"))
        self.assertFalse(demo._fits(wide, "square"))
        role = lambda n: demo._image_role(ImageChooserBlock(), n)  # noqa: E731
        self.assertEqual((role("hero_background"), role("logo"), role("photo")), ("wide", "square", "photo"))

    @override_settings(STORAGES=STORAGES)
    def test_role_placeholder_image_in_its_collection(self):
        img = demo.placeholder_image("wide")
        self.assertEqual((img.width, img.height), (1600, 900))
        self.assertEqual(img.collection.name, demo.PLACEHOLDER_COLLECTION)
        self.assertEqual(demo.placeholder_image("wide").pk, img.pk)    # reused

    @override_settings(PRBLM_BUILDER_PLACEHOLDER_IMAGES=False)
    def test_no_placeholder_when_off(self):
        self.assertIsNone(demo.placeholder_image("square"))


class DemoContentScoreTests(TestCase):
    def setUp(self):
        demo.reset_caches()

    def test_pattern_field_gets_a_value_that_validates(self):
        block = blocks.StructBlock([
            ("title", blocks.CharBlock()),
            ("link", blocks.RegexBlock(regex=r"^/[a-z0-9/-]*$", required=True)),
        ])
        value = demo.validated(block, "menu_item", block.to_python({"title": "Menu", "link": "Some words"}))
        self.assertIsNone(demo.problem(block, value))
        self.assertEqual(value["link"], "/")

    def test_score_counts_filled_fields_before_length(self):
        block = blocks.StructBlock([
            ("title", blocks.CharBlock()), ("text", blocks.TextBlock()),
            ("image", ImageChooserBlock(required=False)),
            ("items", blocks.ListBlock(blocks.CharBlock())),
        ])
        long_one = {"title": "", "text": "x" * 5000, "image": None, "items": []}
        full_one = {"title": "Hi", "text": "Short", "image": 7, "items": ["a", "b"]}
        self.assertGreater(demo._score(block, full_one), demo._score(block, long_one))
        no_image = {"title": "Hi", "text": "Short", "image": None, "items": ["a", "b", "c"]}
        self.assertEqual(demo._score(block, no_image)[0], demo._score(block, full_one)[0])
        self.assertEqual(demo._score(block, full_one)[1], 1)


class DemoContentFreshnessTests(TestCase):
    """Real content for demos is rebuilt when published content changes — not on a timer."""

    def setUp(self):
        from unittest import mock

        from prblm_builder import demo
        self.demo = demo
        demo.reset_caches()
        patcher = mock.patch.object(demo, "STAMP_EVERY", 0)     # check on every call
        patcher.start()
        self.addCleanup(patcher.stop)

    def page(self, slug, text):
        body = json.dumps([{"type": "heading", "value": text, "id": str(uuid.uuid4())}])
        page = Page.objects.get(depth=2).add_child(instance=StandardPage(title=slug, slug=slug, body=body))
        page.save_revision().publish()
        return page

    def used_on(self):
        from tests.testapp.models import StandardPage as SP
        from prblm_builder import registry
        _f, sb = registry.stream_block_for(SP)
        return {p.slug for p in self.demo.usage("heading", sb.child_blocks["heading"])}

    def test_nothing_rebuilt_while_nothing_changes(self):
        self.page("one", "First")
        first = self.demo._index()
        self.assertIs(self.demo._index(), first)

    def test_publish_shows_at_once(self):
        self.page("one", "First")
        self.assertEqual(self.used_on(), {"one"})
        self.page("two", "Second")                         # no reset_caches, no waiting
        self.assertEqual(self.used_on(), {"one", "two"})

    def test_drafts_dont_rebuild_and_unpublish_removes(self):
        page = self.page("one", "First")
        first = self.demo._index()
        page.title = "Draft change"
        page.save_revision()                               # a draft: demo content ignores it
        self.assertIs(self.demo._index(), first)
        page.unpublish()
        self.assertEqual(self.used_on(), set())


class ValidDemoValueTests(TestCase):
    """Synthesised demo content passes the block's own validation, also for third-party
    blocks with rules we can't know about."""

    class ThirdPartyLink(blocks.StructBlock):
        # Shaped like wagtail-link-block's LinkBlock: a "link to" dropdown, one field per
        # type (with validators), and a clean() that requires the chosen type's field.
        link_to = blocks.ChoiceBlock(choices=[("page", "Page"), ("custom_url", "URL")], required=False)
        page = blocks.PageChooserBlock(required=False)
        custom_url = blocks.CharBlock(required=False, validators=[URLValidator()])
        destination = blocks.CharBlock(required=False, validators=[URLValidator()])

        def clean(self, value):
            value = super().clean(value)
            kind = value.get("link_to")
            if kind and not value.get(kind):
                from wagtail.blocks import StructBlockValidationError
                raise StructBlockValidationError(block_errors={kind: ValidationError("Required")})
            return value

    def block(self):
        b = blocks.StructBlock([("heading", blocks.CharBlock()), ("button", self.ThirdPartyLink())])
        b.set_name("hero_test")
        return b

    def test_demo_value_is_valid(self):
        b = self.block()
        value = demo_value(b, "hero_test")
        b.clean(value)                                    # raises if invalid
        # One consistent link (0.7): the type and only its field.
        kind = value["button"]["link_to"]
        self.assertIn(kind, ("page", "custom_url"))
        self.assertTrue(value["button"][kind])
        self.assertFalse(value["button"]["custom_url" if kind == "page" else "page"])
        self.assertTrue(value["heading"])                 # the rest of the demo stays

    def test_unknown_validated_field_still_validates(self):
        b = self.block()
        value = demo_value(b, "hero_test")
        b.clean(value)                                    # raises if invalid

    def test_snippet_chooser_gets_a_snippet(self):
        from wagtail.snippets.blocks import SnippetChooserBlock
        from prblm_builder.blocks.models import SiteHeader
        SiteHeader.objects.create(name="Main")
        b = SnippetChooserBlock("prblm_builder_blocks.SiteHeader")
        self.assertEqual(demo_value(b, "header").name, "Main")


class MatchByClassTests(TestCase):
    """The site's own block on the Builder page under another name (``site_card`` =
    LandingPage's ``card``) is the same block."""

    def builder_block(self, name):
        from prblm_builder.blocks.models import BuilderPage
        return BuilderPage.body.field.stream_block.child_blocks[name]

    def test_block_key(self):
        from tests.examples.blocks import CardBlock
        self.assertEqual(registry.block_key("a", CardBlock()), registry.block_key("b", CardBlock()))
        self.assertEqual(registry.block_key("a", CardBlock()), ("class", "tests.examples.blocks.CardBlock"))
        # Wagtail's generic blocks say nothing about the content: matched by name.
        self.assertEqual(registry.block_key("intro", blocks.RichTextBlock()), ("name", "intro"))

    def test_shares_real_content_across_names(self):
        from tests.examples.models import LandingPage
        Page.objects.get(depth=2).add_child(instance=LandingPage(
            title="L", slug="l", body=json.dumps([{"type": "card", "id": "c1", "value": {
                "title": "Real card title", "text": "", "link": {"label": "Go", "link_type": "url",
                                                                 "url": "https://example.com"}}}])))
        __import__("prblm_builder.demo").demo.reset_caches()
        value, page = __import__("prblm_builder.demo").demo.real_instance("site_card", self.builder_block("site_card"))
        self.assertEqual(value["title"], "Real card title")
        self.assertEqual(page.title, "L")

    def test_library_lists_it_once_under_the_sites_name(self):
        names = [n for (n, builtin), b in registry.library_blocks().items()
                 if type(b).__name__ == "CardBlock"]
        self.assertEqual(names, ["card"])


class FieldByFieldDemoTextTests(TestCase):
    """A section added with demo content and then partly edited: only the fields someone
    changed count as real content (for other pages' new sections and the Block library)."""

    def setUp(self):
        demo.reset_caches()
        self.sb = StandardPage.body.field.stream_block
        self.hero = self.sb.child_blocks["hero"]

    def publish(self, body):
        page = home().add_child(instance=StandardPage(
            title="P", slug="p-" + uuid.uuid4().hex[:6], body=json.dumps(body)))
        page.save_revision().publish()
        demo.reset_caches()
        return page

    def test_edited_fields_are_borrowed_demo_fields_are_not(self):
        raw = seed(self.sb, "hero", "s1")
        self.publish([dict(raw[0], value=dict(raw[0]["value"], text="Written by a person"))])
        value, page = demo.real_instance("hero", self.hero)
        self.assertIsNotNone(page)
        self.assertEqual(value["text"], "Written by a person")
        # The demo title isn't taken from that page: it's filled in again like any field
        # with nothing real (here it comes out the same).
        stored = dict(raw[0]["value"], text="Written by a person")
        kept = demo._without_demo_fields(self.hero, self.hero.to_python(stored), stored,
                                         demo.seeded_record("s1")[1])
        self.assertEqual(set(kept), {"text"})

    def test_untouched_demo_section_is_not_borrowed(self):
        self.publish(seed(self.sb, "hero", "s2"))
        self.assertEqual(demo.real_instance("hero", self.hero), (None, None))

    def test_only_settings_changed_is_still_demo_content(self):
        raw = seed(self.sb, "banner", "s3")
        tone = raw[0]["value"]["tone"]
        self.publish([dict(raw[0], value=dict(raw[0]["value"], tone="loud" if tone != "loud" else "calm"))])
        self.assertEqual(demo.real_instance("banner", self.sb.child_blocks["banner"]), (None, None))

    def test_records_from_1x_without_field_hashes(self):
        """1.x recorded one hash per section: once edited, the whole section counts."""
        raw = seed(self.sb, "hero", "s4")
        SeededSection.objects.filter(section_id="s4").update(field_hashes={})
        demo.reset_caches()
        self.publish([dict(raw[0], value=dict(raw[0]["value"], text="Edited"))])
        value, _page = demo.real_instance("hero", self.hero)
        self.assertEqual((value["title"], value["text"]), (raw[0]["value"]["title"], "Edited"))


class UneditedAfterEditorSaveTests(TestCase):
    def test_editor_normalisation_is_not_an_edit(self):
        """Saving through Wagtail's form turns empty text into "" and adds data-block-key
        to rich text — the section is still unedited."""
        from prblm_builder.blocks.sections.conversion import FAQBlock
        block = FAQBlock()
        stored = json.loads(json.dumps(block.get_prep_value(block.get_default())))
        for item in stored["items"]:
            item["value"]["answer"] = item["value"]["answer"].replace("<p>", '<p data-block-key="ab12c">', 1)
        stored["anchor_id"] = ""
        self.assertTrue(previews.is_unedited(block, "faq", stored))
        stored["heading"] = "Really edited"
        self.assertFalse(previews.is_unedited(block, "faq", stored))


class NotEditedYetTests(TestCase):
    def setUp(self):
        previews._DEFAULTS.clear()

    def test_unrecorded_section_with_the_default_is_unedited(self):
        block = blocks.StructBlock([("title", blocks.CharBlock(default="Your headline"))])
        stored = block.get_prep_value(block.get_default())
        self.assertTrue(previews.is_unedited(block, "intro", stored))
        self.assertFalse(previews.is_unedited(block, "intro", {"title": "Changed"}))

    def test_old_generator_is_gone(self):
        for name in ("synth_value", "synth_demo", "legacy_unedited", "real_instance_for"):
            self.assertFalse(hasattr(previews, name), name)
