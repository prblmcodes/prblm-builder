from django.urls import include, path, reverse
from wagtail import hooks
from wagtail.admin.menu import Menu, MenuItem, SubmenuMenuItem

from . import views

app_name = "prblm_builder"
# The builder is the page editor's "Content" tab (see panels.LayoutBuilderPanel); these
# views serve it (previews, new sections) and the Block library. ``builder`` /
# ``builder_new`` are old addresses that now redirect.
urlpatterns = [
    path("layout-new/", views.builder_new, name="builder_new"),
    path("demo/", views.demo, name="demo"),
    path("preview/", views.preview, name="preview"),
    path("page-canvas/", views.page_canvas, name="page_canvas"),
    path("page-around/", views.page_around, name="page_around"),
    path("new-section/", views.new_section, name="new_section"),
    path("page/<int:page_id>/", views.builder, name="builder"),
]


@hooks.register("register_admin_urls")
def register_builder_urls():
    return [path("page-builder/", include((urlpatterns, app_name), namespace=app_name))]


# The plugin's own "Prblm Builder" section (``PRBLM_BUILDER_MENU_LABEL``) in the admin sidebar. Its sub-items come from
# the ``register_prblm_builder_menu_item`` hook, so the optional blocks app can add its
# Theme / Header & footer pages. The section hides itself when it has no items.
MENU_HOOK = "register_prblm_builder_menu_item"


class PageBuilderMenuItem(SubmenuMenuItem):
    """The "Prblm Builder" admin menu, with the plugin's version at the foot of its flyout
    (like Wagtail's "Wagtail v…" under Settings)."""

    def render_component(self, request):
        from wagtail.admin.ui.sidebar import SubMenuItem

        from . import __version__
        return SubMenuItem(
            self.name, self.label, self.menu.render_component(request),
            icon_name=self.icon_name, classname=self.classname, attrs=self.attrs,
            footer_text=f"prblm-builder v{__version__}",
        )


@hooks.register("register_admin_menu_item")
def register_page_builder_menu():
    from . import settings as cfg
    return PageBuilderMenuItem(
        cfg.menu_label(),
        Menu(register_hook_name=MENU_HOOK),
        name="prblm-builder",
        icon_name="grip",
        order=850,
    )


class BlockLibraryMenuItem(MenuItem):
    """Shown only while the Block library is enabled. Checked per request: Wagtail
    builds its menus once, so a ``return None`` in the hook would be cached forever."""

    def is_shown(self, request):
        from . import settings as cfg
        return cfg.demo_enabled() and super().is_shown(request)


@hooks.register(MENU_HOOK)
def register_block_library_menu_item():
    """The Block library — every block with a live demo preview (admin-only)."""
    return BlockLibraryMenuItem(
        "Block library",
        reverse("prblm_builder:demo"),
        name="prblm-builder-library",
        icon_name="grip",
        order=100,
    )


# Two-column block forms: always for the built-in blocks (forms marked ``pbk-form``) and
# the plugin's own forms; for the site's own blocks too with
# PRBLM_BUILDER_SITE_BLOCK_COLUMNS. The CSS does the layout (instant); the script only
# widens a short field left without a partner.
@hooks.register("insert_global_admin_css")
def form_columns_css():
    from django.templatetags.static import static
    from django.utils.html import format_html_join

    from . import settings as cfg
    from .assets import version
    files = ["prblm_builder/form-columns.css"]
    if cfg.site_block_columns():
        files.append("prblm_builder/form-columns-site.css")
    v = version()
    return format_html_join("", '<link rel="stylesheet" href="{}?v={}">', ((static(f), v) for f in files))


@hooks.register("insert_global_admin_js")
def form_columns_js():
    from django.templatetags.static import static
    from django.utils.html import format_html

    from . import settings as cfg
    from .assets import version
    return format_html('<script src="{}?v={}" data-site-blocks="{}" defer></script>',
                       static("prblm_builder/form-columns.js"), version(),
                       "1" if cfg.site_block_columns() else "0")
