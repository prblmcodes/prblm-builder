"""Header / Footer designs (2.2): the built-in Header comes as Classic / Centred / Minimal,
the Footer as Columns / Simple / Centred — the same content laid out differently. Each
design is its own entry in the builder and the Block library; adding a Header / Footer
starts from a gallery of the designs."""
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from wagtail import blocks as wb
from wagtail.models import Page

from prblm_builder import registry
from prblm_builder.blocks.models import SiteFooter, SiteHeader, chrome_content
from prblm_builder.blocks.sections.site import FooterBlock, HeaderBlock
from tests.helpers import editor_url
from tests.testapp.models import BlocksPage

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


def render(block, value):
    return block.render(value, context={"request": RequestFactory().get("/")})


class DesignFieldTests(TestCase):
    def test_choices_and_defaults(self):
        self.assertEqual(registry.designs(HeaderBlock()),
                         ("design", [("classic", "Classic"), ("centred", "Centred"), ("minimal", "Minimal")]))
        self.assertEqual(registry.designs(FooterBlock()),
                         ("design", [("columns", "Columns"), ("simple", "Simple"), ("centred", "Centred")]))
        self.assertEqual(HeaderBlock().get_default()["design"], "classic")
        self.assertEqual(FooterBlock().get_default()["design"], "columns")

    def test_stored_before_designs_is_classic(self):
        """Headers / Footers saved before 2.2 have no design: they keep today's layout."""
        h = HeaderBlock()
        value = h.to_python({"site_name": "Old", "menu": []})
        self.assertEqual(value["design"], "classic")
        self.assertIn("pbk-header--classic", render(h, value))
        f = FooterBlock()
        self.assertIn("pbk-footer--columns", render(f, f.to_python({"site_name": "Old"})))

    def test_site_blocks_dont_get_designs(self):
        """Built-in blocks only (a public option would be a 2.x promise)."""
        class SiteBlock(wb.StructBlock):
            design = wb.ChoiceBlock(choices=[("a", "A"), ("b", "B")])

            class Meta:
                prblm_designs = "design"
        self.assertEqual(registry.designs(SiteBlock()), (None, []))

    def test_with_design_ignores_unknown_values(self):
        h = HeaderBlock()
        self.assertEqual(registry.with_design(h, h.get_default(), "nope")["design"], "classic")
        self.assertEqual(registry.with_design(h, h.get_default(), "minimal")["design"], "minimal")


@override_settings(STORAGES=STORAGES)
class RenderTests(TestCase):
    def value(self, block, design):
        return registry.with_design(block, block.get_default(), design)

    def test_header_designs(self):
        h = HeaderBlock()
        centred = render(h, self.value(h, "centred"))
        self.assertIn("pbk-header--centred", centred)
        self.assertIn('class="pbk-nav__cta"', centred)
        minimal = render(h, self.value(h, "minimal"))
        self.assertIn("pbk-header--minimal", minimal)
        # Minimal: the button sits on the bar, not inside the menu.
        self.assertIn('class="pbk-header__cta"', minimal)
        self.assertNotIn('class="pbk-nav__cta"', minimal)

    def test_footer_designs(self):
        f = FooterBlock()
        simple = render(f, self.value(f, "simple"))
        self.assertIn("pbk-footer--simple", simple)
        self.assertIn('class="pbk-footer__links"', simple)
        self.assertNotIn("pbk-footer__title", simple)          # no column titles
        self.assertNotIn("One or two sentences", simple)       # no description
        centred = render(f, self.value(f, "centred"))
        self.assertIn("pbk-footer__desc", centred)
        self.assertIn("Privacy policy", centred)              # every column's links
        columns = render(f, f.get_default())
        self.assertIn("pbk-footer__title", columns)

    def test_css_is_scoped(self):
        from django.contrib.staticfiles import finders
        css = open(finders.find("prblm_builder/blocks/blocks.css")).read()
        for rule in (".pbk-header--minimal .pbk-header__toggle{display:inline-flex}",
                     ".pbk-header--centred .pbk-nav{display:contents}",
                     ".pbk-footer__links{display:flex"):
            self.assertIn(rule, css)


@override_settings(STORAGES=STORAGES)
class BuilderAndLibraryTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("des", "des@example.com", "pw"))
        root = Page.objects.get(depth=1)
        self.page = root.add_child(instance=BlocksPage(title="Designs", slug="designs"))

    def test_palette_has_one_entry_per_design(self):
        html = self.client.get(editor_url(self.page)).content.decode()
        for design, label in (("classic", "Header — Classic"), ("centred", "Header — Centred"),
                              ("minimal", "Header — Minimal"), ("simple", "Footer — Simple")):
            self.assertIn(f'data-design="{design}"', html)
            self.assertIn(f'data-label="{label}"', html)
        self.assertIn("&block=header&design=minimal&trim=1", html)

    def test_new_section_and_preview_take_the_design(self):
        scope = f"page={self.page.pk}"
        r = self.client.get(reverse("prblm_builder:new_section") + f"?{scope}&block=header&design=centred")
        self.assertEqual(r.json()["state"]["design"], ["centred"])     # a ChoiceBlock's form state
        r = self.client.get(reverse("prblm_builder:new_section") + f"?{scope}&block=header")
        self.assertEqual(r.json()["state"]["design"], ["classic"])
        html = self.client.get(reverse("prblm_builder:preview") + f"?{scope}&block=footer&design=simple").content.decode()
        self.assertIn("pbk-footer--simple", html)



@override_settings(STORAGES=STORAGES)
class GalleryTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("gal", "gal@example.com", "pw"))

    def test_library_cards_per_design(self):
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        for card in ("bl-builtin-header--classic", "bl-builtin-header--centred", "bl-builtin-header--minimal",
                     "bl-builtin-footer--columns", "bl-builtin-footer--simple", "bl-builtin-footer--centred"):
            self.assertIn(f'id="{card}"', html)
        self.assertIn("&amp;design=centred", html)
        self.assertIn("Logo in the middle, the menu in a row below it", html)   # the design's own note
        self.assertIn("(any design)", open(__import__("prblm_builder").__path__[0] + "/templates/prblm_builder/demo.html").read())

    def add_url(self, model):
        return reverse(f"wagtailsnippets_prblm_builder_blocks_{model._meta.model_name}:add")

    def test_adding_starts_with_the_gallery(self):
        r = self.client.get(self.add_url(SiteHeader))
        self.assertTemplateUsed(r, "prblm_builder/blocks/design_gallery.html")
        html = r.content.decode()
        self.assertEqual(html.count('class="pbd-card"'), 3)
        self.assertIn("?design=minimal", html)
        self.assertIn("block=header&amp;builtin=1&amp;design=centred", html)
        r = self.client.get(self.add_url(SiteFooter))
        self.assertEqual(r.content.decode().count('class="pbd-card"'), 3)

    def test_a_design_opens_the_form_with_its_content(self):
        r = self.client.get(self.add_url(SiteHeader) + "?design=minimal")
        self.assertTemplateNotUsed(r, "prblm_builder/blocks/design_gallery.html")
        content = r.context["form"].initial["content"]
        self.assertEqual(content[0].value["design"], "minimal")

    def test_new_content_in_a_design(self):
        self.assertEqual(chrome_content("footer", "centred")[0]["value"]["design"], "centred")
        self.assertEqual(chrome_content("header")[0]["value"]["design"], "classic")
