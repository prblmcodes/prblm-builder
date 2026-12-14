"""Preview frames: the site's assets and template, per-site settings, render errors."""
import uuid

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from wagtail import blocks
from wagtail.models import Page, Site

from prblm_builder import previews, sites, views


STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

def home():
    return Page.objects.get(depth=2)


@override_settings(STORAGES=STORAGES, PRBLM_BUILDER_PREVIEW_CSS=["css/global.css"],
                   PRBLM_BUILDER_PREVIEW_SITES={"shop.example.com": {"css": ["shop/main.css"],
                                                                     "body_class": "shop"}})
class PerSitePreviewTests(TestCase):
    def setUp(self):
        self.shop = Site.objects.create(hostname="shop.example.com", root_page=home(), site_name="Shop")

    def test_config_falls_back_to_global(self):
        self.assertEqual(sites.config(site=Site.objects.get(is_default_site=True))["css"], ["css/global.css"])

    def test_site_entry_overrides(self):
        conf = sites.config(site=self.shop)
        self.assertEqual((conf["css"], conf["body_class"]), (["shop/main.css"], "shop"))
        self.assertEqual(conf["js"], [])                      # not set → global

    def test_frame_uses_the_sites_css(self):
        html = previews.frame("<p>x</p>", None, site=self.shop)
        self.assertIn('href="/static/shop/main.css"', html)
        self.assertNotIn("global.css", html)

    def test_library_has_a_site_switcher(self):
        self.client.force_login(get_user_model().objects.create_superuser("ps", "ps@example.com", "pw"))
        html = self.client.get(reverse("prblm_builder:demo") + "?site=shop.example.com").content.decode()
        self.assertIn('aria-label="Preview as site"', html)       # tabs (few sites)
        self.assertIn('href="?site=shop.example.com" aria-current="page"', html)
        self.assertIn("site=shop.example.com\"", html)


class SiteMatchingTests(TestCase):
    def setUp(self):
        home = Page.objects.get(depth=2)
        self.landing = Site.objects.create(hostname="landing.localhost", port=8000, root_page=home,
                                           site_name="Landing")
        self.other = Site.objects.create(hostname="other.test", root_page=home, site_name="Other")

    def entry(self, site, conf):
        with override_settings(PRBLM_BUILDER_PREVIEW_SITES=conf):
            return sites.entry_for(site)

    def test_order(self):
        conf = {"landing.localhost:8000": {"n": 1}, "landing.localhost": {"n": 2},
                "Landing": {"n": 3}, "landing.*": {"n": 4}}
        self.assertEqual(self.entry(self.landing, conf)["n"], 1)
        del conf["landing.localhost:8000"]
        self.assertEqual(self.entry(self.landing, conf)["n"], 2)
        del conf["landing.localhost"]
        self.assertEqual(self.entry(self.landing, conf)["n"], 3)   # site name
        del conf["Landing"]
        self.assertEqual(self.entry(self.landing, conf)["n"], 4)   # wildcard
        self.assertIsNone(self.entry(self.other, conf))

    @override_settings(PRBLM_BUILDER_PREVIEW_SITES={"landing.*": {"css": ["landing.css"]}},
                       PRBLM_BUILDER_PREVIEW_CSS=["global.css"])
    def test_fallback_warns_once_and_shows_in_switcher(self):
        sites._WARNED.clear()
        with self.assertLogs("prblm_builder", level="WARNING") as logs:
            self.assertEqual(sites.config(site=self.other)["css"], ["global.css"])
            sites.config(site=self.other)
        self.assertEqual(len(logs.output), 1)
        labels = dict(sites.choices())
        self.assertIn("uses the default preview settings", labels["other.test"])
        self.assertNotIn("default preview settings", labels["landing.localhost"])
        self.assertEqual(sites.config(site=self.landing)["css"], ["landing.css"])


@override_settings(STORAGES=STORAGES, PRBLM_BUILDER_PREVIEW_TEMPLATE="testapp/preview_shell.html")
class PreviewTemplateTests(TestCase):
    def test_section_rendered_inside_the_sites_template(self):
        html = previews.frame('<section loading="lazy">Hi</section>', None)
        self.assertIn('<body x-data="{ open: false }">', html)
        self.assertIn(previews.SECTION_START + "<section", html)
        self.assertIn("</section>" + previews.SECTION_END, html)
        self.assertNotIn('loading="lazy"', html)


@override_settings(PRBLM_BUILDER_PREVIEW_BODY_ATTRS={"x-data": "{ open: false }", "class": "extra",
                                                     "bad name": "x", "data-x": '"<q>'},
                   PRBLM_BUILDER_PREVIEW_HTML_ATTRS={"data-theme": "light"},
                   PRBLM_BUILDER_PREVIEW_BODY_CLASS="font-body")
class PreviewShellTests(TestCase):
    def test_marker_and_attributes(self):
        html = previews.frame("<p>x</p>", None)
        self.assertIn('<html class="prblm-canvas" data-theme="light">', html)
        self.assertIn('<body class="font-body extra" x-data="{ open: false }"', html)
        self.assertIn('data-x="&quot;&lt;q&gt;"', html)          # escaped
        self.assertNotIn("bad name", html)                         # invalid names dropped
        self.assertIn("animation-duration:0s", html)

    @override_settings(PRBLM_BUILDER_REDUCE_MOTION=False)
    def test_reduce_motion_off(self):
        html = previews.frame("<p>x</p>", None)
        self.assertIn('class="prblm-canvas"', html)                # the marker always
        self.assertNotIn("animation-duration:0s", html)

    @override_settings(PRBLM_BUILDER_PREVIEW_TEMPLATE="testapp/preview_shell.html")
    def test_template_mode_marks_the_document(self):
        html = previews.frame("<p>x</p>", None)
        self.assertIn('classList.add("prblm-canvas")', html)
        self.assertIn('<meta name="prblm-preview" content="True">', html)
        self.assertIn('<body x-data="{ open: false }">', html)     # the template's own body
        self.assertNotIn("data-theme", html)                       # attrs settings ignored


class AssetEntryTests(TestCase):
    def test_css_entries(self):
        html = previews.css_tags(["css/a.css", {"href": "https://cdn.x/b.css", "integrity": "sha-1",
                                                "crossorigin": "anonymous"}, {"inline": "p{color:red}"}])
        self.assertIn('<link rel="stylesheet" href="/static/css/a.css">', html)
        self.assertIn('href="https://cdn.x/b.css" integrity="sha-1" crossorigin="anonymous"', html)
        self.assertIn("<style>p{color:red}</style>", html)

    def test_js_entries_keep_order_and_options(self):
        html = previews.js_tags([{"inline": "window.X = 1"}, {"src": "js/app.js", "type": "module"},
                                 {"src": "js/alpine.js", "defer": True}, {"importmap": {"imports": {}}}])
        self.assertLess(html.index("window.X"), html.index("app.js"))
        self.assertIn('<script src="/static/js/app.js" type="module"></script>', html)
        self.assertIn('<script src="/static/js/alpine.js" defer></script>', html)
        self.assertIn('<script type="importmap">', html)


@override_settings(STORAGES=STORAGES, PRBLM_BUILDER_PREVIEW_CSS=["css/site.css", "https://cdn.example.com/x.css"],
                   PRBLM_BUILDER_PREVIEW_JS=["js/site.js"],
                   PRBLM_BUILDER_HEADER_TEMPLATE="testapp/header.html")
class SiteAssetsInWagtailPreviewTests(TestCase):
    """Wagtail's preview renders with a fake request using the Site's hostname / port; the
    site's CSS must not be tied to that host."""

    def test_asset_urls_are_root_relative(self):
        self.assertEqual(previews.asset_urls(["css/site.css", "https://cdn.example.com/x.css"]),
                         ["/static/css/site.css", "https://cdn.example.com/x.css"])

    def test_builder_page_preview_links_site_css_without_host(self):
        from prblm_builder.blocks.models import BuilderPage
        Site.objects.update(hostname="example.org", port=8123)
        page = Page.objects.get(depth=2).add_child(instance=BuilderPage(
            title="P", slug="p-" + uuid.uuid4().hex[:5], header_choice="site", body="[]"))
        request = page.make_preview_request()
        html = request.content.decode() if hasattr(request, "content") else str(request)
        self.assertIn('href="/static/css/site.css"', html)
        self.assertIn('src="/static/js/site.js"', html)
        self.assertNotIn("example.org:8123/static", html)


@override_settings(STORAGES=STORAGES)
class VersionedAssetsTests(TestCase):
    def test_canvas_assets_are_versioned(self):
        from django.template.loader import render_to_string
        from prblm_builder.assets import version
        html = render_to_string("prblm_builder/demo.html", {"groups": [], "kinds": []})
        self.assertIn("prblm_builder/builder.css?v=" + version(), html)


class InertLinksTests(TestCase):
    def test_shell_and_template_mode(self):
        self.assertIn('closest("a[href],area[href]")', previews.frame("<a href='/x'>x</a>", None))
        with self.settings(PRBLM_BUILDER_PREVIEW_TEMPLATE="testapp/preview_shell.html"):
            self.assertIn('closest("a[href],area[href]")', previews.frame("<a href='/x'>x</a>", None))


class FlagTests(TestCase):
    def test_preview_requests_are_flagged(self):
        request = RequestFactory().get("/")
        views._render_block(blocks.CharBlock(), "Hi", request)
        self.assertTrue(request.is_prblm_preview)


class RenderErrorTests(TestCase):
    def test_render_errors_are_logged_and_named(self):
        class Broken(blocks.CharBlock):
            def render(self, value, context=None):
                raise ValueError("template is missing")
        request = RequestFactory().get("/")
        with self.assertLogs("prblm_builder", "WARNING"):
            html = views._render_block_safe(Broken(), "x", request)
        self.assertIn("ValueError: template is missing", html)
