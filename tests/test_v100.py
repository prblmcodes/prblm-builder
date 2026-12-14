"""1.0: stable release — package metadata, the "can't save" check in the Layout tab, the
deprecation path for renamed settings, and 0.6's demo generator gone."""
import json
import tomllib
import uuid
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from wagtail import blocks
from wagtail.models import Page

from prblm_builder import checks, previews
from prblm_builder import settings as cfg
from tests.testapp.models import StandardPage

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "prblm_builder" / "static" / "prblm_builder"


class PackageTests(TestCase):
    def test_stable_and_supported_pythons(self):
        meta = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
        self.assertEqual(meta["version"].split(".")[0], "1")
        self.assertIn("Development Status :: 5 - Production/Stable", meta["classifiers"])
        self.assertIn("Programming Language :: Python :: 3.15", meta["classifiers"])
        self.assertIn('"3.15"', (ROOT / ".github" / "workflows" / "test.yml").read_text())

    def test_compatibility_promise_is_documented(self):
        text = (ROOT / "docs" / "UPGRADING.md").read_text()
        self.assertIn("## Versions and compatibility", text)
        for hook in ("prblm_builder_chrome", "prblm_builder_chrome_for_page", "prblm_builder_page_options",
                     "prblm_builder_swatch_colors", "register_prblm_builder_menu_item"):
            self.assertIn(hook, text)


class CantSaveCheckTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("v1", "v1@example.com", "pw"))
        body = json.dumps([{"type": "heading", "value": "Hi", "id": str(uuid.uuid4())}])
        self.page = Page.objects.get(depth=2).add_child(instance=StandardPage(title="T", slug="t1", body=body))

    def test_bar_is_there_and_hidden(self):
        html = self.client.get(reverse("wagtailadmin_pages:edit", args=[self.page.pk])).content.decode()
        self.assertIn('class="prblm-cant-save" role="alert" hidden', html)
        self.assertIn("Layout changes can't be saved on this Wagtail version", html)
        self.assertIn('panel.closest("form")', html)

    def test_canvas_writes_only_into_the_edit_form(self):
        js = (STATIC / "builder.js").read_text()
        self.assertIn('host.closest("form")', js)
        self.assertNotIn('d.querySelector("form")', js)          # never just any form


class RenamedSettingTests(TestCase):
    RENAMED = {"PRBLM_BUILDER_OLD_DEMO": ("PRBLM_BUILDER_DEMO", "1.1")}

    def test_old_name_still_works_and_warns(self):
        with mock.patch.dict(cfg.RENAMED_SETTINGS, self.RENAMED), \
                override_settings(PRBLM_BUILDER_OLD_DEMO=False):
            self.assertFalse(cfg.demo_enabled())
            warnings = checks.renamed_settings(None)
        self.assertEqual([w.id for w in warnings], ["prblm_builder.W002"])
        self.assertIn("PRBLM_BUILDER_DEMO", warnings[0].msg)

    def test_new_name_wins(self):
        with mock.patch.dict(cfg.RENAMED_SETTINGS, self.RENAMED), \
                override_settings(PRBLM_BUILDER_OLD_DEMO=False, PRBLM_BUILDER_DEMO=True):
            self.assertTrue(cfg.demo_enabled())

    def test_no_warning_without_old_names(self):
        self.assertEqual(checks.renamed_settings(None), [])


class NotEditedYetTests(TestCase):
    def setUp(self):
        previews._DEFAULTS.clear()

    def test_unrecorded_section_with_the_default_is_unedited(self):
        block = blocks.StructBlock([("title", blocks.CharBlock(default="Your headline"))])
        stored = block.get_prep_value(block.get_default())
        self.assertTrue(previews.is_unedited(block, "intro", stored))
        self.assertFalse(previews.is_unedited(block, "intro", {"title": "Changed"}))

    def test_old_generator_is_gone(self):
        for name in ("synth_value", "synth_demo", "legacy_unedited", "real_instance_for"):
            self.assertFalse(hasattr(previews, name), name)


class VersionNoteTests(TestCase):
    def test_code_version_matches_the_package(self):
        import prblm_builder
        meta = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
        self.assertEqual(prblm_builder.__version__, meta["version"])

    def test_shown_in_the_sidebar_and_the_library(self):
        import wagtail

        import prblm_builder
        self.client.force_login(get_user_model().objects.create_superuser("vn", "vn@example.com", "pw"))
        label = f"prblm-builder {prblm_builder.__version__} · Wagtail {wagtail.__version__}"
        html = self.client.get(reverse("prblm_builder:builder_new") + "?model=testapp.StandardPage&embed=1").content.decode()
        self.assertIn(label, html)
        self.assertIn(label, self.client.get(reverse("prblm_builder:demo")).content.decode())
