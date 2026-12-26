"""Panels of the built-in blocks app's admin forms."""
from django.urls import reverse
from wagtail.admin.panels import Panel


class ChromePreviewPanel(Panel):
    """A Header / Footer form's live preview (2.2): the header / footer as the site shows
    it, updated while the form changes, at desktop / tablet / phone width; clicking a
    text in it focuses its field (``chrome-preview.js``)."""

    def __init__(self, kind="", **kwargs):
        kwargs.setdefault("heading", "Preview")
        super().__init__(**kwargs)
        self.kind = kind

    def clone_kwargs(self):
        kwargs = super().clone_kwargs()
        kwargs["kind"] = self.kind
        return kwargs

    class BoundPanel(Panel.BoundPanel):
        template_name = "prblm_builder/blocks/chrome_preview_panel.html"

        def get_context_data(self, parent_context=None):
            ctx = super().get_context_data(parent_context)
            ctx.update({
                "kind": self.panel.kind,
                "preview_url": reverse("prblm_builder_blocks_chrome_preview", args=[self.panel.kind]),
            })
            return ctx
