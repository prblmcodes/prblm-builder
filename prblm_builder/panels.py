"""The page editor's "Content" tab: the builder canvas with the page's own content panels.

:class:`LayoutBuilderPanel` is a Wagtail panel group. Its children are the model's content
panels (``content_panels``, or the tab that holds the builder's StreamField):

- the **StreamField's own panel** is shown one section at a time, in the builder sidebar,
  when a section is opened for editing (✎ / double-click / right-click "Edit…");
- **every other panel** (title, slug, intro, …) is shown in the sidebar's "Page" tab.

The canvas adds, moves, duplicates and deletes sections through Wagtail's own StreamField
form, so Save draft / Publish save the page exactly as Wagtail would. The plugin attaches
this tab automatically (``integration.py``); you can also build it yourself::

    edit_handler = TabbedInterface([
        ObjectList([LayoutBuilderPanel(content_panels)], heading="Content"),
        ObjectList(promote_panels, heading="Promote"),
    ])

and set ``base_form_class`` to a subclass of :class:`~prblm_builder.forms.LayoutBuilderForm`.
"""
from wagtail.admin.panels import FieldPanel, PanelGroup


def _extract(panels, field_name):
    """``(other_panels, field_panel)``: ``panels`` without the ``FieldPanel`` of
    ``field_name`` (looked for inside panel groups too), and that panel — or ``None``."""
    rest, found = [], None
    for panel in panels:
        if found is None and isinstance(panel, str) and panel == field_name:
            found = FieldPanel(field_name)
            continue
        if found is None and isinstance(panel, FieldPanel) and panel.field_name == field_name:
            found = panel
            continue
        children = getattr(panel, "children", None)
        if found is None and isinstance(panel, PanelGroup) and children:
            inner, hit = _extract(list(children), field_name)
            if hit is not None:
                found = hit
                if inner:
                    kwargs = panel.clone_kwargs()
                    kwargs["children"] = inner
                    rest.append(type(panel)(**kwargs))
                continue
        rest.append(panel)
    return rest, found


class LayoutBuilderPanel(PanelGroup):
    def __init__(self, children=(), *args, **kwargs):
        super().__init__(list(children or ()), *args, **kwargs)

    def on_model_bound(self):
        from . import registry
        self.field_name = registry.target_field_name(self.model) or ""
        children = list(self.children)
        stream = None
        if self.field_name:
            children, stream = _extract(children, self.field_name)
            if stream is None:
                stream = FieldPanel(self.field_name)
        # The StreamField's panel first: the template takes it out of the "Page" list.
        self.children = ([stream] if stream is not None else []) + children
        super().on_model_bound()

    class BoundPanel(PanelGroup.BoundPanel):
        template_name = "prblm_builder/layout_panel.html"

        def get_context_data(self, parent_context=None):
            from .views import builder_context
            ctx = super().get_context_data(parent_context)
            field_name = getattr(self.panel, "field_name", "")
            stream, page_panels = None, []
            for child, identifier in self.visible_children_with_identifiers:
                if stream is None and field_name and getattr(child.panel, "field_name", None) == field_name:
                    stream = child
                else:
                    page_panels.append((child, identifier))
            ctx["stream_panel"] = stream
            ctx["page_panels"] = page_panels
            ctx.update(builder_context(self.request, self.instance, self.form, field_name))
            return ctx


class PageCanvasPanel(PanelGroup):
    """The first tab of a page type listed in ``PRBLM_BUILDER_PAGE_CANVAS`` that has no
    StreamField (2.2): the whole page on a canvas, with the tab's panels in the sidebar's
    Page tab. Clicking a part of the page opens the panel holding the field it shows, in
    the dialog (see ``pagecanvas.py``). Attached by ``integration.enable_canvas``."""

    def __init__(self, children=(), *args, **kwargs):
        super().__init__(list(children or ()), *args, **kwargs)

    def on_model_bound(self):
        from . import pagecanvas
        super().on_model_bound()
        self.parts = pagecanvas.parts(self.children, self.model)

    class BoundPanel(PanelGroup.BoundPanel):
        template_name = "prblm_builder/page_canvas.html"

        def get_context_data(self, parent_context=None):
            from .views import page_canvas_context
            ctx = super().get_context_data(parent_context)
            ids = dict(zip((id(p) for p in self.panel.children), self.panel.child_identifiers))
            parts = {id(p): part for p, part in zip(self.panel.children, self.panel.parts)}
            ctx["canvas_parts"] = [
                (child, ids[id(child.panel)], parts[id(child.panel)])
                for child in self.children if child.is_shown()]
            ctx.update(page_canvas_context(self.request, self.instance, self.panel.parts))
            return ctx
