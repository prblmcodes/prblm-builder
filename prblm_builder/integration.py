"""Auto-attach the builder to every builder-enabled page model.

Called from the app's ``ready()``. For each page model with a buildable StreamField, the
tab that holds that field (normally "Content") becomes the builder: a
:class:`~prblm_builder.panels.LayoutBuilderPanel` holding the tab's panels, moved to the
front. :class:`~prblm_builder.forms.LayoutBuilderForm` is composed onto the model's base
form. Other tabs (Promote, Settings, the site's own) stay as they are. A 1.x "Layout" tab
(a ``LayoutBuilderPanel`` without children, added by hand) is folded in.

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
