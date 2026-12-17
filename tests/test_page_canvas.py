"""2.2: the page canvas (PRBLM_BUILDER_PAGE_CANVAS) — page types listed there.

Test settings list ``CanvasEventPage`` (no StreamField: the page canvas) and
``CanvasMixedPage`` (a StreamField called ``hero``: the builder on it).
"""
import datetime
from unittest import mock

from bs4 import BeautifulSoup
from django.contrib.auth import get_user_model
from django.template import Context, Template
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from wagtail.images.models import Image
from wagtail.images.tests.utils import get_test_image_file
from wagtail.models import Page, Site
from wagtail.test.utils.form_data import inline_formset, nested_form_data, rich_text

from prblm_builder import integration, pagecanvas, pageshell, registry
from prblm_builder import settings as cfg
from prblm_builder.panels import LayoutBuilderPanel, PageCanvasPanel
from tests.testapp.models import CanvasEventPage, CanvasMixedPage, HeroOnlyPage, RichBodyPage


def canvas_panel(model):
    return next(p for p in integration._walk(model.get_edit_handler()) if isinstance(p, PageCanvasPanel))


class SettingTests(TestCase):
    def test_default_and_forms(self):
        with self.settings(PRBLM_BUILDER_PAGE_CANVAS=None):
            self.assertEqual(cfg.page_canvas(), [])
        with self.settings(PRBLM_BUILDER_PAGE_CANVAS="events.EventPage"):
            self.assertEqual(cfg.page_canvas(), ["events.EventPage"])
        with self.settings(PRBLM_BUILDER_PAGE_CANVAS=[" a.B ", ""]):
            self.assertEqual(cfg.page_canvas(), ["a.B"])


class WhichPagesTests(TestCase):
    def test_listed_page_with_a_streamfield_gets_the_builder_on_it(self):
        self.assertEqual(registry.target_field_name(CanvasMixedPage), "hero")
        self.assertIn(CanvasMixedPage, registry.enabled_page_models())
        handler = CanvasMixedPage.get_edit_handler()
        builder = next(p for p in integration._walk(handler) if isinstance(p, LayoutBuilderPanel))
        self.assertEqual(builder.field_name, "hero")

    def test_unlisted_pages_unchanged(self):
        self.assertIsNone(registry.target_field_name(HeroOnlyPage))
        without = dict(registry.pages_without_builder())
        self.assertIn(HeroOnlyPage, without)
        self.assertIn(RichBodyPage, without)

    def test_listed_page_without_a_streamfield_gets_the_page_canvas(self):
        self.assertEqual(registry.page_canvas_models(), [CanvasEventPage])
        self.assertNotIn(CanvasEventPage, dict(registry.pages_without_builder()))
        self.assertNotIn(CanvasEventPage, registry.enabled_page_models())
        first_tab = CanvasEventPage.get_edit_handler().children[0]
        self.assertIsInstance(first_tab.children[0], PageCanvasPanel)
        # Other tabs stay Wagtail's.
        self.assertEqual([t.heading for t in CanvasEventPage.get_edit_handler().children][1:],
                         ["Promote", "Settings"])

    def test_listed_with_page_models_set(self):
        with self.settings(PRBLM_BUILDER_PAGE_MODELS=["testapp.StandardPage"]):
            self.assertIn(CanvasMixedPage, registry.enabled_page_models())

    def test_parts_follow_the_panels(self):
        parts = canvas_panel(CanvasEventPage).parts
        self.assertEqual(parts[0]["fields"], [("title", "Title")])
        self.assertEqual(parts[2]["label"], "When and where")
        self.assertEqual([f for f, _ in parts[2]["fields"]], ["start", "location"])
        self.assertEqual(parts[1]["label"], "Intro")


class EditorTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("pc", "pc@example.com", "pw"))
        self.home = Page.objects.get(depth=1)
        self.page = self.home.add_child(instance=CanvasEventPage(title="Summer fair", slug="fair"))

    def test_edit_view_shows_the_canvas_and_every_field(self):
        html = self.client.get(reverse("wagtailadmin_pages:edit", args=[self.page.pk])).content.decode()
        self.assertIn('class="pb-root pc-root"', html)
        self.assertIn("page-canvas.js", html)
        self.assertIn(f"page-canvas/?page={self.page.pk}", html)
        for name in ("title", "intro", "start", "location", "body", "note"):
            self.assertIn(f'name="{name}"', html)
        self.assertIn('data-label="When and where"', html)
        self.assertNotIn("has no sections", html)

    def test_create_view(self):
        url = reverse("wagtailadmin_pages:add", args=["testapp", "canvaseventpage", self.home.pk])
        html = self.client.get(url).content.decode()
        self.assertIn("page-canvas/?model=testapp.CanvasEventPage", html)
        self.assertIn(f"parent={self.home.pk}", html)


def form(**fields):
    data = {"title": "Summer fair", "slug": "fair", "intro": "", "body": rich_text(""),
            "start": "", "location": "", "image": "", "more": "", "note": "",
            "comments": inline_formset([])}
    data.update(fields)
    return nested_form_data(data)


class RenderTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("pr", "pr@example.com", "pw"))
        self.home = Site.objects.get(is_default_site=True).root_page
        self.other = self.home.add_child(instance=RichBodyPage(title="Programme", slug="programme"))
        self.page = self.home.add_child(instance=CanvasEventPage(title="Summer fair", slug="fair"))
        self.image = Image.objects.create(title="Pic", file=get_test_image_file(filename="fairphoto.png"))
        self.url = reverse("prblm_builder:page_canvas") + f"?page={self.page.pk}"

    def post(self, **fields):
        return self.client.post(self.url, form(**fields)).json()

    def marks(self, html):
        soup = BeautifulSoup(html, "html.parser")
        return {el: (el.get(pagecanvas.PART_ATTR), el.get(pagecanvas.LABEL_ATTR))
                for el in soup.find_all(attrs={pagecanvas.PART_ATTR: True})}, soup

    def test_the_unsaved_form_is_rendered_with_its_fields_marked(self):
        res = self.post(
            title="Midsummer fair", intro="Bring the whole family along for a day of music and food",
            start="2026-06-21 10:30", location="Green park", image=self.image.pk,
            body=rich_text("<p>The fair opens with a parade through the old town.</p><p>Stalls all day.</p>"),
            more=self.other.pk)
        self.assertTrue(res["ok"], res)
        marks, soup = self.marks(res["html"])
        by = {(el.name, tuple(el.get("class") or ())): m for el, m in marks.items()}
        self.assertEqual(by[("h1", ())], ("0", "Title"))                    # climbed from <span>
        self.assertEqual(by[("p", ("lead",))], ("1", "Intro"))              # cut by truncatewords
        self.assertEqual(by[("p", ("when",))], ("2", "Start"))              # a date in the text
        self.assertEqual(by[("img", ("hero",))], ("3", "Image"))
        self.assertEqual(by[("div", ("rich",))], ("4", "Body"))             # the whole rich text
        self.assertEqual(by[("a", ("more",))], ("5", "More"))               # by href
        self.assertEqual(soup.find("prblm-field")[pagecanvas.PART_ATTR], "6")   # marked in the template
        # The header and footer aren't the page's fields.
        self.assertFalse(soup.find("header").find_all(attrs={pagecanvas.PART_ATTR: True}))
        self.assertFalse(soup.find("footer").has_attr(pagecanvas.PART_ATTR))
        self.assertIn("Midsummer fair", soup.find("h1").get_text())         # the unsaved title
        self.assertIsNone(soup.find("wagtail-userbar"))

    def test_nothing_saved(self):
        self.post(title="Not saved")
        self.page.refresh_from_db()
        self.assertEqual(self.page.title, "Summer fair")
        self.assertFalse(self.page.has_unpublished_changes and self.page.title == "Not saved")

    def test_a_value_that_cant_be_used(self):
        res = self.post(start="not a date")
        self.assertFalse(res["ok"])
        self.assertTrue(res["invalid"])
        self.assertIn("Start", res["error"])

    def test_empty_required_field_still_renders(self):
        self.assertTrue(self.post(title="")["ok"])

    def test_render_error_is_reported(self):
        with mock.patch.object(pageshell, "_render", side_effect=ValueError("broken template")):
            res = self.post()
        self.assertEqual(res, {"ok": False, "error": "ValueError: broken template"})

    def test_new_page(self):
        url = reverse("prblm_builder:page_canvas") + f"?model=testapp.CanvasEventPage&parent={self.home.pk}"
        res = self.client.post(url, form(title="Brand new", slug="")).json()
        self.assertTrue(res["ok"], res)
        self.assertIn("Brand new", res["html"])
        self.assertFalse(CanvasEventPage.objects.filter(title="Brand new").exists())

    def test_only_listed_types_and_editors(self):
        url = reverse("prblm_builder:page_canvas") + f"?page={self.other.pk}"
        self.assertEqual(self.client.post(url, {}).status_code, 404)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.client.force_login(get_user_model().objects.create_user("nobody", "n@example.com", "pw"))
        page = self.home.add_child(instance=CanvasEventPage(title="Locked", slug="locked"))
        url = reverse("prblm_builder:page_canvas") + f"?page={page.pk}"
        self.assertIn(self.client.post(url, form()).status_code, (302, 403))


class TagTests(TestCase):
    TEMPLATE = '{% load prblm_builder_tags %}{% prblm_field obj "note" %}<b>x</b>{% endprblm_field %}'

    def render(self, request, obj, page):
        return Template(self.TEMPLATE).render(Context({"request": request, "obj": obj, "page": page}))

    def test_only_on_the_canvas_and_only_for_the_page(self):
        page = CanvasEventPage(title="T", slug="t")
        request = RequestFactory().get("/")
        self.assertEqual(self.render(request, page, page), "<b>x</b>")
        request.prblm_canvas = True
        self.assertEqual(self.render(request, page, page),
                         '<prblm-field data-prblm-field="note" style="display:contents"><b>x</b></prblm-field>')
        self.assertEqual(self.render(request, CanvasEventPage(title="Other"), page), "<b>x</b>")

    def test_the_live_page_has_no_marks(self):
        home = Site.objects.get(is_default_site=True).root_page
        page = home.add_child(instance=CanvasEventPage(title="Live", slug="live", note="n"))
        html = self.client.get(page.url).content.decode()
        self.assertIn("see you there", html)
        self.assertNotIn("prblm-field", html)


class MatchingTests(TestCase):
    def mark(self, html, **values):
        page = CanvasEventPage(title=values.pop("title", "Title here"), slug="m", **values)
        parts = canvas_panel(CanvasEventPage).parts
        return BeautifulSoup(pagecanvas.markup(f"<html><body>{html}</body></html>", page, parts),
                             "html.parser")

    def test_upper_case_and_paragraphs(self):
        soup = self.mark('<p class="loc">GREEN PARK</p><div><p>First paragraph of the long intro.</p><p>x</p></div>',
                         location="Green park", intro="First paragraph of the long intro.\n\nSecond one is here too.")
        self.assertEqual(soup.find("p", class_="loc")[pagecanvas.LABEL_ATTR], "Location")
        self.assertEqual(soup.find("div").p[pagecanvas.LABEL_ATTR], "Intro")

    def test_short_values_and_inside_words_are_not_matched(self):
        soup = self.mark("<p>On</p><p>2026-06-211</p>", location="On",
                         start=datetime.datetime(2026, 6, 21, 10, 0))
        self.assertFalse(soup.find_all(attrs={pagecanvas.PART_ATTR: True}))

    def test_time_element(self):
        soup = self.mark('<time datetime="2026-06-21T10:00">Saturday</time>',
                         start=datetime.datetime(2026, 6, 21, 10, 0))
        self.assertEqual(soup.find("time")[pagecanvas.LABEL_ATTR], "Start")

    def test_first_part_wins_on_one_element(self):
        soup = self.mark("<h2>Same words</h2>", title="Same words", location="Same words")
        self.assertEqual(soup.find("h2")[pagecanvas.LABEL_ATTR], "Title")

    def test_unknown_explicit_field_is_unwrapped(self):
        soup = self.mark('<prblm-field data-prblm-field="nope"><i>y</i></prblm-field>')
        self.assertIsNone(soup.find("prblm-field"))
        self.assertIsNotNone(soup.find("i"))

    @override_settings(PRBLM_BUILDER_HEADER_SELECTOR="#top")
    def test_header_selector_left_out(self):
        page = CanvasEventPage(title="Title here", slug="m")
        html = '<html><body><div id="top"><b>Title here</b></div><h1>Title here</h1></body></html>'
        soup = BeautifulSoup(pagecanvas.markup(html, page, canvas_panel(CanvasEventPage).parts,
                                               header_selector="#top"), "html.parser")
        self.assertFalse(soup.find("b").has_attr(pagecanvas.PART_ATTR))
        self.assertTrue(soup.find("h1").has_attr(pagecanvas.PART_ATTR))
