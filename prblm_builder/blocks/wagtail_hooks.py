"""Admin wiring for the built-in blocks. Theme, Headers and Footers live in the plugin's
"Prblm Builder" sidebar section instead of Wagtail's Settings / Snippets menus."""
from urllib.parse import quote

from django.urls import reverse
from wagtail import hooks
from wagtail.admin.menu import MenuItem
from wagtail.contrib.settings.registry import SettingMenuItem, registry
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import CreateView, SnippetViewSet

from prblm_builder.wagtail_hooks import MENU_HOOK

from . import chrome
from .models import SiteFooter, SiteHeader, ThemeSettings

PREFIX = "prblm-builder-"

# Registered as Wagtail site settings (gives the edit view, per-site values and
# permissions); the Settings-menu entry this adds is removed below.
registry.register(ThemeSettings, icon="sliders", name=PREFIX + "theme")


class DesignCreateView(CreateView):
    """Adding a Header / Footer (2.2): first a gallery of its designs; picking one opens
    Wagtail's form (``?design=…``) with that design's example content. The design can be
    changed later in the form (its Design field)."""

    kind = ""          # "header" / "footer"
    gallery_template = "prblm_builder/blocks/design_gallery.html"

    def _gallery(self):
        return (self.request.method == "GET" and "design" not in self.request.GET
                and "site_template" not in self.request.GET)

    def get_template_names(self):
        return [self.gallery_template] if self._gallery() else super().get_template_names()

    def get_initial_form_instance(self):
        instance = super().get_initial_form_instance() or self.model()
        from prblm_builder.chrome import is_registered

        from .models import chrome_content
        instance.content = chrome_content(self.kind, self.request.GET.get("design"))
        # 2.2: "Your site's header" — shows one of the site's registered templates.
        wanted = self.request.GET.get("site_template") or ""
        if is_registered(self.kind, wanted, request=self.request):
            instance.site_template = wanted
        return instance

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self._gallery():
            from prblm_builder import registry

            from .sections.site import FooterBlock, HeaderBlock
            block = HeaderBlock() if self.kind == "header" else FooterBlock()
            _field, choices = registry.designs(block)
            query = self.request.GET.copy()
            items = []
            for value, label in choices:
                query["design"] = value
                items.append({"value": value, "label": label, "default": value == choices[0][0],
                              "note": registry.design_note(block, value),
                              "url": f"{self.request.path}?{query.urlencode()}",
                              "preview": f"{reverse('prblm_builder:preview')}?block={self.kind}&builtin=1&design={value}"})
            # Then the site's own registered templates, one card each.
            from prblm_builder.chrome import all_templates
            noun = self.model._meta.verbose_name.lower()
            preview = reverse("prblm_builder:preview")
            site_items = []
            for tname, path in all_templates(self.kind):
                query = self.request.GET.copy()
                query.pop("design", None)
                query["site_template"] = path
                site_items.append({
                    "value": path, "label": f"Your site's {noun}" + (f": {tname}" if tname else ""),
                    "note": f"Your template {path}. Its content is changed in code; here you name it "
                            f"and can make it the site default.",
                    "url": f"{self.request.path}?{query.urlencode()}",
                    "preview": f"{preview}?chrome={self.kind}&site_template={quote(path)}"})
            context.update({"designs": items + site_items, "design_kind": self.kind,
                            "design_kind_label": self.model._meta.verbose_name})
        return context


class HeaderCreateView(DesignCreateView):
    kind = "header"


class FooterCreateView(DesignCreateView):
    kind = "footer"


class SiteHeaderViewSet(SnippetViewSet):
    model = SiteHeader
    add_view_class = HeaderCreateView
    icon = "arrow-up"
    menu_label = "Headers"
    add_to_admin_menu = False
    list_display = ["name", "is_default"]


class SiteFooterViewSet(SnippetViewSet):
    model = SiteFooter
    add_view_class = FooterCreateView
    icon = "arrow-down"
    menu_label = "Footers"
    add_to_admin_menu = False
    list_display = ["name", "is_default"]


register_snippet(SiteHeaderViewSet)
register_snippet(SiteFooterViewSet)


@hooks.register("register_admin_urls")
def register_blocks_urls():
    """The Header / Footer form's live preview (2.2)."""
    from django.urls import path

    from . import views
    return [path("page-builder/chrome-preview/<str:kind>/", views.chrome_preview,
                 name="prblm_builder_blocks_chrome_preview")]


@hooks.register("construct_settings_menu")
def hide_from_settings_menu(request, menu_items):
    menu_items[:] = [i for i in menu_items if not i.name.startswith(PREFIX)]


@hooks.register(MENU_HOOK)
def theme_menu_item():
    return SettingMenuItem(ThemeSettings, icon="sliders", name=PREFIX + "theme-page", order=200)


def _snippet_list_url(model):
    return reverse(f"wagtailsnippets_{model._meta.app_label}_{model._meta.model_name}:list")


@hooks.register(MENU_HOOK)
def headers_menu_item():
    return MenuItem("Headers", _snippet_list_url(SiteHeader), name=PREFIX + "headers",
                    icon_name="arrow-up", order=300)


@hooks.register(MENU_HOOK)
def footers_menu_item():
    return MenuItem("Footers", _snippet_list_url(SiteFooter), name=PREFIX + "footers",
                    icon_name="arrow-down", order=310)


@hooks.register("prblm_builder_chrome_for_page")
def builder_page_chrome(kind, request, page, model):
    """A Builder page decides its own header/footer (see chrome.for_page)."""
    return chrome.for_page(kind, request, page, model)


@hooks.register("_prblm_builder_pick_site_template")
def default_site_template(kind, paths):
    """With several site templates registered, the canvas of the site's own page types
    shows the one the site-default Header / Footer points to (core ``chrome.PICK_HOOK``)."""
    return chrome.pick_site_template(kind, paths)


@hooks.register("prblm_builder_chrome")
def site_default_chrome(kind, request, page):
    """Other pages: the site-default header/footer on the canvas."""
    return chrome.render(kind, request, page)


@hooks.register("prblm_builder_page_options")
def builder_page_options(request, page, model):
    """The builder sidebar's "Page" tab for Builder pages: Header and Footer dropdowns."""
    from .models import BuilderPage
    cls = type(page) if page is not None else model
    if cls is None or not isinstance(cls, type):
        return []
    if issubclass(cls, BuilderPage):
        return [chrome.page_option("header", page, request), chrome.page_option("footer", page, request)]
    # The site's own page types: information only (their template decides).
    return [info for info in (chrome.page_info("header", page, request),
                              chrome.page_info("footer", page, request)) if info]


@hooks.register("prblm_builder_swatch_colors")
def theme_swatch_colors(request):
    """The background swatches (Section settings) show this site's Theme colours."""
    from . import theme
    values = theme.values_for(request)
    return {
        "light": values["background_color"],
        "muted": values["muted_background_color"],
        "dark": values["dark_background_color"],
        "brand": values["brand_color"],
    }
