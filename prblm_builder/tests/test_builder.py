"""Integration tests for the page builder, run against whatever builder-enabled
page model the project provides. In this repo that's ``tests.testapp.StandardPage``
(run ``python runtests.py``); inside a host site, ``manage.py test prblm_builder``.
The page model's StreamField needs a ``rich_text`` block."""
import json
import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from wagtail.models import Page

from prblm_builder import registry


def _enabled_model():
    """The first builder-enabled page model whose StreamField has a ``rich_text`` block
    (the tests build content with it)."""
    for model in registry.enabled_page_models():
        _field, stream_block = registry.stream_block_for(model)
        if stream_block is not None and "rich_text" in stream_block.child_blocks:
            return model
    return None


# Tests render templates with {% static %}; use plain static storage so they don't
# require a collectstatic run (production collects assets at deploy time).
@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class BuilderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.model = _enabled_model()
        cls.parent = Page.objects.filter(depth=2).first() or Page.objects.get(depth=1)
        User = get_user_model()
        cls.admin = User.objects.create_superuser("pb-admin", "pb@example.com", "pw")
        if cls.model:
            cls.field = registry.target_field_name(cls.model)
            page = cls.model(title="Builder test", slug="builder-test-%s" % uuid.uuid4().hex[:6], live=False)
            setattr(page, cls.field, json.dumps([
                {"type": "rich_text", "value": "<p>ALPHA</p>", "id": "a1"},
                {"type": "rich_text", "value": "<p>BETA</p>", "id": "b2"},
            ]))
            cls.parent.add_child(instance=page)
            page.save_revision()
            cls.page = page

    def setUp(self):
        if not self.model:
            self.skipTest("no builder-enabled page model in this project")
        self.client.force_login(self.admin)

    def scope(self):
        return f"page={self.page.id}"

    def test_enabled_models_discovered(self):
        self.assertTrue(registry.enabled_page_models())

    def test_editor_shows_the_builder(self):
        r = self.client.get(reverse("wagtailadmin_pages:edit", args=[self.page.id]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'id="pb-canvas"')
        self.assertContains(r, "pb-pitem")            # the palette has blocks
        self.assertContains(r, 'id="pb-config"')

    def test_builder_alone_opens_the_page_editor(self):
        """There's no standalone builder: pages are saved only through Wagtail's editor."""
        r = self.client.get(reverse("prblm_builder:builder", args=[self.page.id]))
        self.assertRedirects(r, reverse("wagtailadmin_pages:edit", args=[self.page.id]),
                             fetch_redirect_response=False)

    def test_one_content_tab_holds_the_builder(self):
        """The plugin merges the StreamField's tab into the builder: one first tab with the
        builder panel, and the save form on the model."""
        from prblm_builder.forms import LayoutBuilderForm
        from prblm_builder.panels import LayoutBuilderPanel
        tabs = self.model.get_edit_handler().children
        self.assertTrue(any(isinstance(c, LayoutBuilderPanel) for c in tabs[0].children))
        self.assertNotIn("Layout", [getattr(c, "heading", "") for c in tabs])
        self.assertTrue(issubclass(self.model.base_form_class, LayoutBuilderForm))

    def test_new_page_gets_the_builder(self):
        args = [self.model._meta.app_label, self.model._meta.model_name, self.parent.id]
        r = self.client.get(reverse("wagtailadmin_pages:add", args=args))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'id="pb-canvas"')
        label = f"{self.model._meta.app_label}.{self.model.__name__}"
        self.assertContains(r, f"model={label}")      # scoped to the model, no page id

    def test_new_section_is_wagtail_form_state(self):
        url = reverse("prblm_builder:new_section") + f"?{self.scope()}&block=rich_text"
        data = self.client.get(url).json()
        self.assertEqual(data["type"], "rich_text")
        self.assertIn("state", data)
        self.assertTrue(data["seeded"]["hash"])

    def test_preview_demo_and_unsaved_section(self):
        base = reverse("prblm_builder:preview")
        self.assertEqual(self.client.get(f"{base}?{self.scope()}&block=rich_text").status_code, 200)
        # The unsaved section below is posted as a plain rich text block's form data; a
        # site's own ``rich_text`` block may be shaped differently (e.g. a section with
        # the text in a field).
        from wagtail.blocks import RichTextBlock
        _field, stream_block = registry.stream_block_for(self.model)
        if not isinstance(stream_block.child_blocks["rich_text"], RichTextBlock):
            self.skipTest("this site's rich_text block isn't a plain RichTextBlock")
        # A section as it is in the editor right now (its form fields, renumbered as the
        # field's only section).
        f = self.field
        post = {f"{f}-count": "1", f"{f}-0-type": "rich_text", f"{f}-0-deleted": "",
                f"{f}-0-order": "0", f"{f}-0-id": "a1",
                f"{f}-0-value": json.dumps({"blocks": [{"key": "k", "text": "UNSAVED TEXT", "type": "unstyled",
                                                        "depth": 0, "inlineStyleRanges": [],
                                                        "entityRanges": []}], "entityMap": {}})}
        r = self.client.post(f"{base}?{self.scope()}", post)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "UNSAVED TEXT")

    def test_block_library_and_every_block_preview(self):
        """The Block library renders, and every block gets a demo preview (synthesised
        content, incl. placeholder images) without erroring."""
        r = self.client.get(reverse("prblm_builder:demo"))
        self.assertEqual(r.status_code, 200)
        skipped = {b["name"] for b in r.context["unpreviewable"]}  # listed separately
        base = reverse("prblm_builder:preview")
        for name in registry.all_blocks():
            if name in skipped:
                continue
            r = self.client.get(f"{base}?block={name}")
            self.assertEqual(r.status_code, 200, name)
            self.assertNotContains(r, "Preview unavailable", msg_prefix=name)

    def test_preview_bad_params_are_404(self):
        base = reverse("prblm_builder:preview")
        for qs in ("model=nodot&block=rich_text", "model=no.Such&block=rich_text",
                   "page=abc&block=rich_text", "block=no_such_block"):
            self.assertEqual(self.client.get(f"{base}?{qs}").status_code, 404, qs)

    def test_page_scoped_views_need_edit_permission(self):
        User = get_user_model()
        nobody = User.objects.create_user("pb-nobody", "n@example.com", "pw")
        self.client.force_login(nobody)
        for name in ("preview", "new_section"):
            r = self.client.get(reverse(f"prblm_builder:{name}") + f"?{self.scope()}&block=rich_text")
            self.assertNotEqual(r.status_code, 200, name)
