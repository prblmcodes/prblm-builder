"""The sidebar's palette and the Block library."""
import json
import uuid
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from wagtail import blocks
from wagtail.models import Page, Site

from prblm_builder import demo, registry, sites, views
from tests.helpers import editor_url
from tests.testapp.models import StandardPage


STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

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

ROOT = Path(__file__).resolve().parent.parent

STATIC = ROOT / "prblm_builder" / "static" / "prblm_builder"

def home():
    return Page.objects.get(depth=2)


@override_settings(STORAGES=STORAGES)
class FoldTests(TestCase):
    """v0.4 Phase 2: foldable kinds/groups in the palette and the Block library."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("fd", "fd@example.com", "pw"))

    def test_library_has_fold_controls_matching_sidebar_and_main(self):
        r = self.client.get(reverse("prblm_builder:demo"))
        html = r.content.decode()
        self.assertIn('data-fold-store="library"', html)
        self.assertIn("prblm_builder/fold.js", html)
        for kind in r.context["kinds"]:
            # one button in the sidebar + one in the preview column, same key
            self.assertEqual(html.count(f'data-fold="{kind["key"]}"'), 2)
            self.assertEqual(html.count(f'data-fold-body="{kind["key"]}"'), 2)
            for group in kind["groups"]:
                self.assertEqual(html.count(f'data-fold="{group["key"]}"'), 2)

    def test_palette_kinds_and_groups(self):
        from tests.testapp.models import BlocksPage
        page = Page.objects.get(depth=2).add_child(instance=BlocksPage(title="Fold", slug="fold-x"))
        r = self.client.get(editor_url(page.id))
        self.assertTrue(r.context["show_kinds"])
        self.assertEqual([k["key"] for k in r.context["palette"]], ["builtin", "site"])
        self.assertContains(r, 'data-fold="builtin:page-openers"')
        self.assertContains(r, 'class="pb-pgroup-items" data-fold-body="builtin:page-openers"')
        self.assertContains(r, 'data-fold-store="palette"')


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
        url = reverse("wagtailadmin_pages:add", args=["testapp", "standardpage", Page.objects.get(depth=2).pk])
        with mock.patch.object(views, "_new_section_problem",
                               side_effect=lambda n, b: "x: This field is required" if n == "heading" else ""):
            html = self.client.get(url).content.decode()
        self.assertEqual(html.count("pb-pitem--incomplete"), 1)
        self.assertIn("Needs your content before publishing", html)


class OrderTests(TestCase):
    def groups(self):
        a, b, c = blocks.CharBlock(), blocks.CharBlock(), blocks.CharBlock()
        return [("Alpha", [("a1", a, "A one"), ("a2", b, "A two")]), ("Beta", [("b1", c, "B one")])]

    def test_usage_order(self):
        counts = {"a1": 0, "a2": 3, "b1": 5}
        out = registry.order_by_usage(self.groups(), lambda n, b: counts[n])
        self.assertEqual([g for g, _ in out], ["Beta", "Alpha"])
        self.assertEqual([n for n, _b, _l in out[1][1]], ["a2", "a1"])

    def test_ties_alphabetical_and_alpha_setting(self):
        out = registry.order_by_usage(self.groups(), lambda n, b: 0)
        self.assertEqual([g for g, _ in out], ["Alpha", "Beta"])
        with override_settings(PRBLM_BUILDER_BLOCK_ORDER="alpha"):
            out = registry.order_by_usage(self.groups(), lambda n, b: {"b1": 9}.get(n, 0))
            self.assertEqual([g for g, _ in out], ["Alpha", "Beta"])


class SiteTabsTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("st", "st@example.com", "pw"))

    @override_settings(PRBLM_BUILDER_PREVIEW_SITES={"localhost": {"css": ["x.css"]}})
    def test_hidden_with_one_site_whatever_the_settings(self):
        self.assertEqual(Site.objects.count(), 1)
        self.assertEqual(sites.choices(), [])
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertNotIn('aria-label="Preview as site"', html)
        self.assertNotIn('<select class="bl-site"', html)

    def test_tabs_with_several_sites(self):
        Site.objects.create(hostname="landing.example.com", root_page=Page.objects.get(depth=2), site_name="Landing")
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn('class="bl-sites" aria-label="Preview as site"', html)
        self.assertIn(">All sites</a>", html)

    def test_dropdown_beyond_five_sites(self):
        for i in range(6):
            Site.objects.create(hostname=f"s{i}.example.com", root_page=Page.objects.get(depth=2))
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn('<select class="bl-site"', html)


@override_settings(STORAGES=STORAGES)
class LibraryAndPaletteMarkupTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        self.client.force_login(get_user_model().objects.create_superuser("lm", "lm@example.com", "pw"))

    def test_library_cards_and_pills(self):
        from django.urls import reverse
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn('class="bl-card-side"', html)
        self.assertIn("data-kind-filter", html)
        self.assertIn('data-kind-block="builtin"', html)
        self.assertIn("background:#dde4f0", html)

    def test_layout_palette_pills(self):
        from django.urls import reverse
        from prblm_builder.blocks.models import BuilderPage
        page = Page.objects.get(depth=2).add_child(instance=BuilderPage(title="B", slug="b-pills", body="[]"))
        html = self.client.get(editor_url(page.id)).content.decode()
        self.assertIn('data-kind="site"', html)
        self.assertIn('data-kind-block="builtin"', html)

    def test_canvas_js(self):
        js = (STATIC / "builder.js").read_text()
        self.assertIn("function drawSpace", js)
        self.assertIn("function filterPalette", js)


class SiteUsageTests(TestCase):
    def test_usage_per_site_and_all_sites_choice(self):
        from prblm_builder import demo
        from tests.examples.blocks import CardBlock
        from tests.examples.models import LandingPage
        root = Page.get_first_root_node()
        other_home = root.add_child(instance=Page(title="Other home", slug="other-home"))
        other = Site.objects.create(hostname="other.test", root_page=other_home, site_name="Other")
        card = {"type": "card", "value": {"title": "T", "text": "", "link": {"label": "", "link_type": "url", "url": ""}}}
        for parent in (Page.objects.get(depth=2, slug="home"), other_home):
            parent.add_child(instance=LandingPage(title="L", slug="l-" + uuid.uuid4().hex[:5],
                                                  body=json.dumps([dict(card, id=str(uuid.uuid4()))])))
        demo.reset_caches()
        self.assertEqual(len(demo.usage("card", CardBlock())), 2)
        self.assertEqual(len(demo.usage("card", CardBlock(), other)), 1)
        self.assertEqual(sites.choices()[-1], ("all", "All sites"))


@override_settings(STORAGES=STORAGES)
class LibrarySourceLineTests(TestCase):
    def setUp(self):
        demo.reset_caches()
        self.client.force_login(get_user_model().objects.create_superuser("ls", "ls@example.com", "pw"))

    def test_every_card_says_where_its_content_comes_from(self):
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertEqual(html.count('class="bl-card"'), html.count('<p class="bl-source'))
        self.assertIn("Built-in example", html)
        self.assertIn("Placeholder — publish a page that uses this block", html)

    def test_source_kinds(self):
        from prblm_builder.blocks.sections.heroes import HeroBlock
        sb = StandardPage.body.field.stream_block
        self.assertEqual(demo.source(HeroBlock(), "hero"), ("builtin", None))
        self.assertEqual(demo.source(sb.child_blocks["promo"], "promo")[0], "preview")
        self.assertEqual(demo.source(sb.child_blocks["banner"], "banner"), ("placeholder", None))
        page = home().add_child(instance=StandardPage(title="Real", slug="real-src", body=json.dumps([
            {"type": "banner", "id": "r1", "value": {"title": "Ours", "tone": "calm", "show_border": False}}])))
        page.save_revision().publish()
        demo.reset_caches()
        kind, src = demo.source(sb.child_blocks["banner"], "banner")
        self.assertEqual((kind, src.pk), ("real", page.pk))
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn('Example from: <a href="%s"' % reverse("wagtailadmin_pages:edit", args=[page.pk]), html)


@override_settings(STORAGES=STORAGES)
class LibraryPageThemeTests(TestCase):
    """The Block library is its own page (no Wagtail admin stylesheet): it loads its own
    layout and colours, and follows the user's Wagtail theme."""

    def setUp(self):
        demo.reset_caches()
        self.user = get_user_model().objects.create_superuser("th", "th@example.com", "pw")
        self.client.force_login(self.user)

    def test_loads_its_page_styles(self):
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn("prblm_builder/library.css", html)
        self.assertLess(html.index("prblm_builder/builder.css"), html.index("prblm_builder/library.css"))
        css = (Path(views.__file__).parent / "static" / "prblm_builder" / "library.css").read_text()
        for rule in (".pb-bar{", "body.pb .pb-wrap{", "body.pb .pb-search{", "html.w-theme-dark{",
                     "html.w-theme-system{"):
            self.assertIn(rule, css)
        self.assertNotIn("<strong>Layout</strong>", html)

    def test_follows_the_users_wagtail_theme(self):
        from wagtail.users.models import UserProfile
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn('class="w-theme-system', html)
        profile = UserProfile.get_for_user(self.user)
        profile.theme = "dark"
        profile.save()
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn('class="w-theme-dark', html)


class SameNameDifferentBlocksTests(TestCase):
    """2.1 (C1): two page types give the same name to different blocks — both are listed,
    told apart by their class, and each card previews its own block."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("sn", "sn@example.com", "pw"))

    def test_registry_lists_both(self):
        entries = [e for e in registry.library_entries() if e["name"] == "hero_section"]
        classes = sorted(type(e["block"]).__name__ for e in entries)
        self.assertEqual(classes, ["HomeHeroBlock", "InnerHeroBlock"])
        self.assertTrue(all(e["clash"] for e in entries))
        self.assertEqual(len({registry.entry_id(e) for e in entries}), 2)

    def test_library_shows_two_cards_with_class_names(self):
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn("Hero Section (HomeHeroBlock)", html)
        self.assertIn("Hero Section (InnerHeroBlock)", html)
        self.assertIn('id="bl-hero_section--homeheroblock"', html)
        self.assertIn('id="bl-hero_section--innerheroblock"', html)
        self.assertIn("?model=testapp.ClashIndexPage&amp;field=body&amp;block=hero_section", html)

    def test_each_card_previews_its_own_block(self):
        url = reverse("prblm_builder:preview")
        home = self.client.get(url + "?model=testapp.ClashHomePage&field=body&block=hero_section&demo=1").content.decode()
        inner = self.client.get(url + "?model=testapp.ClashIndexPage&field=body&block=hero_section&demo=1").content.decode()
        self.assertIn('class="home-hero"', home)
        self.assertIn('class="inner-hero"', inner)

    def test_field_must_be_a_streamfield(self):
        url = reverse("prblm_builder:preview")
        self.assertEqual(self.client.get(url + "?model=testapp.ClashHomePage&field=title&block=x").status_code, 404)
        self.assertEqual(self.client.get(url + "?model=testapp.ClashHomePage&field=nope&block=x").status_code, 404)

    def test_old_builtin_preview_urls_still_work(self):
        url = reverse("prblm_builder:preview")
        self.assertEqual(self.client.get(url + "?block=hero&demo=1&builtin=1").status_code, 200)


class LibraryPageTypesTests(TestCase):
    """2.1 (D1, D2): where each block can be added, a page-type filter, and the page types
    that have no builder (with the reason)."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("pt", "pt@example.com", "pw"))

    def test_can_be_added_on_and_filter(self):
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn("Can be added on: Clash index page", html)
        self.assertIn('id="bl-ptype"', html)
        self.assertIn('<option value="testapp.ClashIndexPage">Clash index page</option>', html)
        self.assertIn('data-models="testapp.ClashIndexPage"', html)

    def test_page_types_without_the_builder(self):
        reasons = {registry.model_label(m): r for m, r in registry.pages_without_builder()}
        self.assertEqual(reasons["testapp.RichBodyPage"], "its “body” field is a rich text field, not a StreamField")
        self.assertIn("its StreamField (hero) isn't named in PRBLM_BUILDER_FIELD_NAMES", reasons["testapp.HeroOnlyPage"])
        self.assertEqual(reasons["testapp.RestrictedHome"], "it has no StreamField")
        self.assertNotIn("testapp.StandardPage", reasons)
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn('id="bl-without-builder"', html)
        self.assertIn("<code>testapp.RichBodyPage</code>", html)

    @override_settings(PRBLM_BUILDER_PAGE_MODELS=["testapp.StandardPage"])
    def test_left_out_by_page_models(self):
        reasons = {registry.model_label(m): r for m, r in registry.pages_without_builder()}
        self.assertEqual(reasons["testapp.ClashHomePage"], "it isn't listed in PRBLM_BUILDER_PAGE_MODELS")
