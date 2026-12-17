"""Auto-attach the builder to every builder-enabled page model.

Called from the app's ``ready()``. For each page model with a buildable StreamField, the
tab that holds that field (normally "Content") becomes the builder: a
:class:`~prblm_builder.panels.LayoutBuilderPanel` holding the tab's panels, moved to the
front. :class:`~prblm_builder.forms.LayoutBuilderForm` is composed onto the model's base
form. Other tabs (Promote, Settings, the site's own) stay as they are. A 1.x "Layout" tab
(a ``LayoutBuilderPanel`` without children, added by hand) is folded in.

Page types listed in ``PRBLM_BUILDER_PAGE_CANVAS`` without a StreamField get the page
canvas instead (``enable_canvas``); other page types without the builder get a note at the
top of their editor (``note_model``).

Defensive by design: any failure for a model just means that model keeps Wagtail's normal
editor — never a broken admin (the error is logged to the ``prblm_builder`` logger).
"""
import logging

from .forms import LayoutBuilderForm
from .panels import LayoutBuilderPanel

logger = logging.getLogger("prblm_builder")


def _walk(panel):
    yield panel
    for child in getattr(panel, "children", None) or []:
        yield from _walk(child)


def _builder_panels(tab):
    return [p for p in _walk(tab) if isinstance(p, LayoutBuilderPanel)]


def _holds_field(tab, field_name):
    from wagtail.admin.panels import FieldPanel
    for p in _walk(tab):
        if p == field_name or (isinstance(p, FieldPanel) and p.field_name == field_name):
            return True
    return False


def enable_model(model):
    from wagtail.admin.forms import WagtailAdminPageForm
    from wagtail.admin.panels import ObjectList, TabbedInterface

    from . import registry

    existing = model.__dict__.get("edit_handler")
    if existing is None:
        inherited = getattr(model, "edit_handler", None)
        # A parent page type's editor that this plugin made holds the *parent's* panels:
        # this model gets its own (from the editor the parent had before, which Wagtail
        # would have handed down, else from this model's own panels).
        if inherited is not None and getattr(inherited, "_prblm_made_for", None) is not None:
            existing = getattr(inherited, "_prblm_base", None)
        else:
            existing = inherited
    if getattr(existing, "_prblm_made_for", None) is model:
        return                                     # done already
    tabs = list(getattr(existing, "children", None) or []) if existing is not None else []
    # Already set up by hand for 2.x (a builder panel that holds panels): leave it.
    if any(bp.children for tab in tabs for bp in _builder_panels(tab)):
        return
    if not tabs:
        tabs = [
            ObjectList(model.content_panels, heading="Content"),
            ObjectList(model.promote_panels, heading="Promote"),
            ObjectList(model.settings_panels, heading="Settings"),
        ]
    # A 1.x "Layout" tab (an empty LayoutBuilderPanel): drop the builder panel, keep any
    # other panels it held (e.g. ``builder_layout_panels``) with the builder.
    extra = []
    kept = []
    for tab in tabs:
        if _builder_panels(tab):
            extra += [p for p in getattr(tab, "children", []) if not isinstance(p, LayoutBuilderPanel)]
        else:
            kept.append(tab)
    tabs = kept
    field_name = registry.target_field_name(model)
    # The builder joins the tab that holds the field; if none does, the first tab (the
    # builder then brings its own panel for the field).
    index = next((i for i, tab in enumerate(tabs) if _holds_field(tab, field_name)), 0)
    if not tabs:
        tabs = [None]
    content = list(getattr(tabs[index], "children", None) or [])
    heading = getattr(tabs[index], "heading", None) or "Content"
    # Fields the builder sidebar's "Page" tab writes into (e.g. the Builder page's header
    # and footer): rendered hidden, saved like any other field.
    for panel in list(getattr(model, "builder_layout_panels", None) or []):
        if panel not in extra:
            extra.append(panel)
    merged = ObjectList([LayoutBuilderPanel(content), *extra], heading=heading)
    tabs.pop(index)
    handler = TabbedInterface([merged, *tabs])   # first tab: Wagtail opens it by default
    handler._prblm_made_for = model
    handler._prblm_base = existing
    model.edit_handler = handler
    # Compose the save wiring onto whatever base form the model already uses, so a
    # model with its own base_form_class (e.g. a form page) keeps it.
    orig = getattr(model, "base_form_class", None) or WagtailAdminPageForm
    if not issubclass(orig, LayoutBuilderForm):
        model.base_form_class = type(
            f"Layout{model.__name__}Form", (LayoutBuilderForm, orig), {})
    # Drop any cached edit handler so the new one takes effect.
    for attr in ("_edit_handler", "get_edit_handler"):
        try:
            getattr(model, attr).cache_clear()
        except Exception:
            pass


def enable_canvas(model):
    """A page type listed in ``PRBLM_BUILDER_PAGE_CANVAS`` without a StreamField (2.2): its
    first tab becomes a :class:`~prblm_builder.panels.PageCanvasPanel` holding that tab's
    panels. Other tabs, and the model's form, stay as they are."""
    from wagtail.admin.panels import ObjectList, TabbedInterface

    from .panels import PageCanvasPanel
    existing = _existing_handler(model)
    if getattr(existing, "_prblm_made_for", None) is model:
        return
    base = existing
    if existing is None:
        existing = _default_tabs(model)
    if not isinstance(existing, TabbedInterface) or not existing.children:
        return
    tabs = list(existing.children)
    first = tabs[0]
    if not isinstance(first, ObjectList):
        return
    if any(isinstance(p, PageCanvasPanel) for p in _walk(first)):
        return                                     # set up by hand
    tabs[0] = type(first)(**{**first.clone_kwargs(), "children": [PageCanvasPanel(first.children)]})
    _install(model, type(existing)(**{**existing.clone_kwargs(), "children": tabs}), base)


def _existing_handler(model):
    existing = model.__dict__.get("edit_handler")
    if existing is None:
        inherited = getattr(model, "edit_handler", None)
        if inherited is not None and getattr(inherited, "_prblm_made_for", None) is not None:
            existing = getattr(inherited, "_prblm_base", None)
        else:
            existing = inherited
    return existing


def _default_tabs(model):
    from wagtail.admin.panels import ObjectList, TabbedInterface
    return TabbedInterface([
        ObjectList(model.content_panels, heading="Content"),
        ObjectList(model.promote_panels, heading="Promote"),
        ObjectList(model.settings_panels, heading="Settings"),
    ])


def _install(model, handler, base):
    handler._prblm_made_for = model
    handler._prblm_base = base
    model.edit_handler = handler
    for attr in ("_edit_handler", "get_edit_handler"):
        try:
            getattr(model, attr).cache_clear()
        except Exception:
            pass


NO_BUILDER_NOTE = (
    '<p class="pb-no-builder"><strong>This page type has no sections, so it uses '
    "Wagtail's normal form.</strong><br>For developers: {reason}. See the Block library's "
    "list of page types without the builder.</p>")


def note_model(model, reason):
    """A page type without the builder: Wagtail's help box at the top of its first tab
    says so, with the reason for developers — so editors know why some pages show the
    canvas and others don't. Only Wagtail's usual tabbed editor is changed; any other
    edit handler is left alone."""
    from django.utils.html import escape
    from wagtail.admin.panels import HelpPanel, ObjectList, TabbedInterface

    existing = _existing_handler(model)
    if getattr(existing, "_prblm_made_for", None) is model:
        return
    base = existing
    if existing is None:
        existing = _default_tabs(model)
    if not isinstance(existing, TabbedInterface) or not existing.children:
        return
    tabs = list(existing.children)
    first = tabs[0]
    if not isinstance(first, ObjectList):
        return
    help_panel = HelpPanel(content=NO_BUILDER_NOTE.format(reason=escape(reason)))
    tabs[0] = type(first)(**{**first.clone_kwargs(), "children": [help_panel, *first.children]})
    _install(model, type(existing)(**{**existing.clone_kwargs(), "children": tabs}), base)


def autoenable():
    from . import registry
    try:
        models = registry.enabled_page_models()
    except Exception:
        logger.exception("prblm-builder: couldn't list the page types for the builder")
        return
    for model in models:
        try:
            enable_model(model)
        except Exception:
            logger.exception("prblm-builder: couldn't add the builder to %s", model.__name__)
            continue
    try:
        without = registry.pages_without_builder()
    except Exception:
        logger.exception("prblm-builder: couldn't list the page types without the builder")
        return
    for model in registry.page_canvas_models():
        try:
            enable_canvas(model)
        except Exception:
            logger.exception("prblm-builder: couldn't add the page canvas to %s", model.__name__)
    for model, reason in without:
        try:
            note_model(model, reason)
        except Exception:
            logger.exception("prblm-builder: couldn't add the note to %s", model.__name__)
