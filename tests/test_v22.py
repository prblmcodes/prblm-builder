"""2.2: the page's own content around the sections, the sidebar's hide button and the
phone layout (the parts Django can see; the layout itself is checked in a browser)."""
import json
import re

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from wagtail.models import Page

from prblm_builder import pageshell
from tests.helpers import editor_url
from tests.testapp.models import CanvasEventPage, ShellPage, StandardPage


def builder_config(html):
    return json.loads(re.search(r'id="pb-config" type="application/json">(.*?)</script>', html, re.S).group(1))


def form_data(page, **fields):
    data = {"title": page.title, "slug": page.slug, "body-count": "0"}
    data.update(fields)
    return data


class ParseAroundTests(TestCase):
    HTML = ("<html><head></head><body><a class='skip' href='#m'>Skip</a>"
            "<header id='top'>Top</header><svg style='display:none'><symbol id='i'></symbol></svg>"
            "<main id='m'><h1>Title</h1><p class='lead'>Intro</p><div class='col'>"
            "<template data-prblm-slot='a'></template><template data-prblm-slot='b'></template>"
            "</div><aside>Related</aside></main><footer id='end'>End</footer>"
            "<script>window.x=1</script><wagtail-userbar>u</wagtail-userbar></body></html>")

    def test_above_and_below_keep_their_column_without_header_footer_or_scripts(self):
        shell = pageshell.parse(self.HTML)
        self.assertIn('<main id="m"><h1>Title</h1><p class="lead">Intro</p><div class="col"></div></main>', shell.above)
        self.assertIn("Skip", shell.above)
        for gone in ("Top", "End", "Related", "<script", "<symbol", "userbar", "<template"):
            self.assertNotIn(gone, shell.above)
        self.assertEqual(shell.below, '<main id="m"><div class="col"></div><aside>Related</aside></main>')

    def test_nothing_visible_gives_nothing(self):
        html = ("<html><body><header>Top</header><main><template data-prblm-slot='a'></template></main>"
                "<footer>End</footer></body></html>")
        shell = pageshell.parse(html)
        self.assertEqual((shell.above, shell.below), ("", ""))

    def test_a_page_without_slots_has_no_content_around(self):
        shell = pageshell.parse("<html><body><h1>Only a title</h1></body></html>")
        self.assertEqual((shell.above, shell.below), ("", ""))

    def test_the_header_is_left_out_even_when_a_template_setting_shows_another(self):
        shell = pageshell.parse(self.HTML, header_selector="a.skip")
        self.assertNotIn("Skip", shell.above)
        self.assertNotIn("Top", shell.above)


@override_settings(PRBLM_BUILDER_PREVIEW_FROM_PAGE=True)
class AroundViewTests(TestCase):
    def setUp(self):
        pageshell.clear_cache()
        self.user = get_user_model().objects.create_superuser("av", "av@example.com", "pw")
        self.client.force_login(self.user)
        self.page = Page.objects.get(depth=1).add_child(instance=ShellPage(
            title="Shell", slug="shell", body=[("prose", {"text": "Hello"})]))
        self.page.save_revision().publish()

    def url(self, query):
        return reverse("prblm_builder:page_around") + "?" + query

    def test_the_editor_turns_it_on(self):
        html = self.client.get(editor_url(self.page)).content.decode()
        self.assertEqual(builder_config(html)["around"], self.url(f"page={self.page.pk}"))
        self.assertIn('data-chrome="above"', html)
        self.assertIn('data-chrome="below"', html)

    def test_renders_the_unsaved_title(self):
        res = self.client.post(self.url(f"page={self.page.pk}"), form_data(self.page, title="Typed title")).json()
        self.assertTrue(res["ok"])
        self.assertIn("<h1>Typed title</h1>", res["above"])
        self.assertIn('<link href="/static/css/site.css" rel="stylesheet"/>', res["above"])
        self.assertNotIn("Site header", res["above"])
        self.assertNotIn("Hello", res["above"])                  # never the sections
        self.assertEqual(res["below"], "")

    def test_the_sections_in_the_form_are_not_needed(self):
        res = self.client.post(self.url(f"page={self.page.pk}"), {"title": "No sections sent", "slug": "shell"}).json()
        self.assertTrue(res["ok"], res)
        self.assertIn("No sections sent", res["above"])

    def test_a_new_page_keeps_an_empty_title_empty(self):
        root = Page.objects.get(depth=1)
        res = self.client.post(self.url(f"model=testapp.ShellPage&parent={root.pk}"),
                               {"title": "", "slug": "", "body-count": "0"}).json()
        self.assertTrue(res["ok"], res)
        self.assertIn("<h1></h1>", res["above"])

    def test_needs_permission(self):
        self.client.force_login(get_user_model().objects.create_user("nobody", "n@example.com", "pw"))
        r = self.client.post(self.url(f"page={self.page.pk}"), form_data(self.page))
        self.assertIn(r.status_code, (302, 403))

    def test_post_only(self):
        self.assertEqual(self.client.get(self.url(f"page={self.page.pk}")).status_code, 405)

    def test_a_page_type_without_the_builder(self):
        event = Page.objects.get(depth=1).add_child(instance=CanvasEventPage(title="Ev", slug="ev"))
        r = self.client.post(self.url(f"page={event.pk}"), {"title": "Ev", "slug": "ev"})
        self.assertEqual(r.status_code, 404)


class AroundOffTests(TestCase):
    def test_off_without_previews_from_the_page(self):
        user = get_user_model().objects.create_superuser("ao", "ao@example.com", "pw")
        self.client.force_login(user)
        page = Page.objects.get(depth=1).add_child(instance=StandardPage(title="Off", slug="off"))
        html = self.client.get(editor_url(page)).content.decode()
        self.assertEqual(builder_config(html)["around"], "")
        self.assertNotIn('data-chrome="above"', html)
        r = self.client.post(reverse("prblm_builder:page_around") + f"?page={page.pk}",
                             {"title": "Off", "slug": "off", "body-count": "0"})
        self.assertEqual(r.status_code, 404)


class SidebarAndPhoneTests(TestCase):
    """The hide button, the floating button that brings the sidebar back and the phone bar are in
    both editors; the old "Wider preview" button is gone."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("sb", "sb@example.com", "pw"))
        root = Page.objects.get(depth=1)
        self.builder_page = root.add_child(instance=StandardPage(title="B", slug="b"))
        self.canvas_page = root.add_child(instance=CanvasEventPage(title="C", slug="c"))

    def test_builder(self):
        html = self.client.get(editor_url(self.builder_page)).content.decode()
        for part in ('class="pb-collapse"', 'class="pb-show"', 'class="pb-mbar"', "data-pb-mbar-sec",
                     'data-pb-sidebar-open="sections"', 'data-pb-sidebar-open="page"', "prblm_builder/sidebar.js"):
            self.assertIn(part, html)
        self.assertNotIn("pb-expand", html)
        self.assertLess(html.index("prblm_builder/sidebar.js"), html.index("prblm_builder/builder.js"))

    def test_page_canvas(self):
        html = self.client.get(editor_url(self.canvas_page)).content.decode()
        for part in ('class="pb-collapse"', 'class="pb-show"', 'class="pb-mbar"', "prblm_builder/sidebar.js"):
            self.assertIn(part, html)
        self.assertLess(html.index("prblm_builder/sidebar.js"), html.index("prblm_builder/page-canvas.js"))


class LibraryPhoneTests(TestCase):
    """The Block library knows the desktop width, to scale Desktop / Tablet down on phones."""

    def test_canvas_width_on_the_page(self):
        self.client.force_login(get_user_model().objects.create_superuser("lib", "lib@example.com", "pw"))
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn('data-canvas-width="1280"', html)
        self.assertIn("deviceWidth", html)
