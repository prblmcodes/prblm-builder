"""2.1: previews inside the site's real page (PRBLM_BUILDER_PREVIEW_FROM_PAGE)."""
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from wagtail.models import Page

from prblm_builder import chrome, pageshell, previews
from tests.helpers import editor_url
from tests.testapp.models import ShellPage, StandardPage


def preview(client, query):
    return client.get(reverse("prblm_builder:preview") + "?" + query).content.decode()


@override_settings(PRBLM_BUILDER_PREVIEW_FROM_PAGE=True, PRBLM_BUILDER_PREVIEW_CSS=["css/settings.css"])
class FromPageTests(TestCase):
    def setUp(self):
        pageshell.clear_cache()
        self.client.force_login(get_user_model().objects.create_superuser("fp", "fp@example.com", "pw"))
        self.page = Page.objects.get(depth=1).add_child(instance=ShellPage(
            title="Shell", slug="shell", body=[("prose", {"text": "Hello"})]))
        self.page.save_revision().publish()

    def test_head_attrs_and_wrapper_from_the_page(self):
        html = preview(self.client, f"page={self.page.pk}&block=prose")
        self.assertIn('<link href="/static/css/site.css" rel="stylesheet"/>', html)
        self.assertIn("@font-face{font-family:Outfit", html)
        self.assertIn('<script src="/static/js/head.js"></script>', html)
        self.assertNotIn("css/settings.css", html)            # not the preview settings
        self.assertIn('data-theme="light"', html)
        self.assertIn('class="prblm-canvas"', html)
        self.assertIn('x-data="{ open: false }"', html)
        self.assertIn('class="antialiased font-sans"', html)
        # The section sits in the page's column, without the page's other content.
        self.assertIn('<main id="main"><div class="container max-w-screen-md">'
                      + previews.SECTION_START, html)
        self.assertIn(previews.SECTION_END + "</div></main>", html)
        self.assertNotIn("<h1>", html)
        self.assertNotIn("Site header", html)
        self.assertIn('<script src="/static/js/site.js"></script>', html)

    def test_wrapper_per_block_type(self):
        html = preview(self.client, f"page={self.page.pk}&block=hero_section")
        self.assertIn('<div class="container max-w-screen-md"><div class="full">' + previews.SECTION_START, html)

    def test_header_and_footer_from_the_page(self):
        header = preview(self.client, f"page={self.page.pk}&chrome=header")
        footer = preview(self.client, f"page={self.page.pk}&chrome=footer")
        self.assertIn('<header class="site-header">Site header for Shell</header>', header)
        self.assertIn('<footer class="site-footer">Site footer</footer>', footer)
        self.assertEqual(chrome.source("header", None, self.page), ("live", ""))

    @override_settings(PRBLM_BUILDER_HEADER_SELECTOR="a.skip", PRBLM_BUILDER_FOOTER_SELECTOR="")
    def test_selectors(self):
        self.assertIn('<a class="skip" href="#main">Skip</a>', chrome.html("header", None, self.page))
        self.assertEqual(chrome.html("footer", None, self.page), "")

    @override_settings(PRBLM_BUILDER_HEADER_TEMPLATE="testapp/header.html")
    def test_a_header_template_still_wins(self):
        self.assertIn("Header for Shell", chrome.html("header", None, self.page))
        self.assertEqual(chrome.source("header", None, self.page)[0], "template")

    def test_page_tab_says_it_is_the_live_header(self):
        html = self.client.get(editor_url(self.page)).content.decode()
        self.assertIn("as on the live page", html)

    def test_post_preview_of_an_unsaved_section(self):
        url = reverse("prblm_builder:preview") + f"?page={self.page.pk}"
        data = {"body-count": "1", "body-0-type": "prose", "body-0-deleted": "",
                "body-0-order": "0", "body-0-id": "x", "body-0-value-text": "Unsaved words"}
        html = self.client.post(url, data).content.decode()
        self.assertIn("Unsaved words", html)
        self.assertIn('<div class="container max-w-screen-md">' + previews.SECTION_START, html)

    def test_a_new_page_uses_the_newest_published_one(self):
        html = preview(self.client, "model=testapp.ShellPage&block=prose")
        self.assertIn('<div class="container max-w-screen-md">' + previews.SECTION_START, html)

    def test_block_render_is_restored(self):
        page = ShellPage.objects.get(pk=self.page.pk)
        pageshell.build(page, None)
        for block in ShellPage._meta.get_field("body").stream_block.child_blocks.values():
            self.assertNotIn("render", block.__dict__)
        self.assertIn("Hello", str(page.body))          # the caller's page is untouched

    def test_failure_falls_back_and_says_so(self):
        with mock.patch("prblm_builder.pageshell._render", side_effect=ValueError("boom")):
            html = preview(self.client, f"page={self.page.pk}&block=prose")
            self.assertIn("css/settings.css", html)            # the preview settings
            editor = self.client.get(editor_url(self.page)).content.decode()
        self.assertIn("Previews couldn&#x27;t use the real page.", editor.replace("'", "&#x27;"))
        self.assertIn("ValueError: boom", editor)


@override_settings(PRBLM_BUILDER_PREVIEW_FROM_PAGE=True)
class TemplateErrorTests(TestCase):
    def test_names_the_page_s_own_error(self):
        pageshell.clear_cache()
        page = Page.objects.get(depth=1).add_child(instance=ShellPage(title="E", slug="err"))
        with mock.patch.object(ShellPage, "get_context", side_effect=KeyError("missing_thing")):
            shell = pageshell.build(ShellPage.objects.get(pk=page.pk), None)
        self.assertFalse(shell.ok)
        self.assertIn("KeyError", shell.error)
        self.assertIn("missing_thing", shell.error)


class FromPageOffTests(TestCase):
    def test_off_by_default(self):
        page = Page.objects.get(depth=1).add_child(instance=StandardPage(title="Off", slug="off"))
        self.assertIsNone(pageshell.get(None, page))


class ParseTests(TestCase):
    def test_guesses_skip_headers_inside_articles_and_userbar(self):
        html = ("<html><head><title>x</title><link rel='canonical' href='/c'><link rel='stylesheet' href='/a.css'>"
                "</head><body><svg style='display:none'><symbol id='i'></symbol></svg>"
                "<div id='app'><header id='top'>Top</header><main><article><header>Card</header>"
                "<template data-prblm-slot='x'></template></article></main><footer id='end'>End</footer></div>"
                "<wagtail-userbar>u</wagtail-userbar><script src='/static/wagtailadmin/js/userbar.js'></script>"
                "<script>window.ok=1</script></body></html>")
        shell = pageshell.parse(html)
        self.assertEqual(shell.header, '<div id="app"><header id="top">Top</header></div>')
        self.assertEqual(shell.footer, '<div id="app"><footer id="end">End</footer></div>')
        self.assertEqual(shell.wrap("x"), ('<div id="app"><main><article>', "</article></main></div>"))
        self.assertNotIn("canonical", shell.head)
        self.assertEqual(shell.stylesheets, ["/a.css"])
        self.assertIn("<symbol", shell.body_end)
        self.assertIn("window.ok=1", shell.body_end)
        self.assertNotIn("userbar", shell.body_end)


class LibraryNotesTests(TestCase):
    def setUp(self):
        pageshell.clear_cache()
        self.client.force_login(get_user_model().objects.create_superuser("ln", "ln@example.com", "pw"))
        page = Page.objects.get(depth=1).add_child(instance=ShellPage(
            title="Live shell", slug="live-shell", body=[("prose", {"text": "Hi"})]))
        page.save_revision().publish()

    @override_settings(PRBLM_BUILDER_PREVIEW_CSS=["css/settings.css"])
    def test_drift_note_without_the_mode(self):
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn("Previews may not look like the site.", html)
        self.assertIn("On the page, not in previews: <code>/static/css/site.css</code>", html)
        self.assertIn("In previews, not on the page: <code>/static/css/settings.css</code>", html)

    @override_settings(PRBLM_BUILDER_PREVIEW_CSS=["css/site.css"])
    def test_no_drift_note_when_they_match(self):
        html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertNotIn("Previews may not look like the site.", html)

    @override_settings(PRBLM_BUILDER_PREVIEW_FROM_PAGE=True)
    def test_mode_on_failure_note_and_cards_on_the_real_page(self):
        with mock.patch("prblm_builder.pageshell._render", side_effect=ValueError("nope")):
            html = self.client.get(reverse("prblm_builder:demo")).content.decode()
        self.assertIn("Some previews couldn&#x27;t use the real page.", html.replace("'", "&#x27;"))
        self.assertIn("Shell page — ValueError: nope", html)
        self.assertNotIn("Previews may not look like the site.", html)
        pageshell.clear_cache()
        card = preview(self.client, "model=testapp.ShellPage&field=body&block=prose&demo=1&trim=1")
        self.assertIn('<div class="container max-w-screen-md">' + previews.SECTION_START, card)
