"""The package: versions, compatibility, migrations, public names."""
import re
import tomllib
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from wagtail import blocks

from prblm_builder import mixins


ROOT = Path(__file__).resolve().parent.parent

OLDEST_WAGTAILCORE = 94     # wagtailcore.0094_alter_page_locale — in Wagtail 6.3, 7.0 and 8.x


class PackageTests(TestCase):
    def test_stable_and_supported_pythons(self):
        meta = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
        self.assertEqual(meta["version"].split(".")[0], "2")
        self.assertIn("Development Status :: 5 - Production/Stable", meta["classifiers"])
        self.assertIn("Programming Language :: Python :: 3.15", meta["classifiers"])
        self.assertIn('"3.15"', (ROOT / ".github" / "workflows" / "test.yml").read_text())

    def test_compatibility_promise_is_documented(self):
        text = (ROOT / "docs" / "UPGRADING.md").read_text()
        self.assertIn("## Versions and compatibility", text)
        for hook in ("prblm_builder_chrome", "prblm_builder_chrome_for_page", "prblm_builder_page_options",
                     "prblm_builder_swatch_colors", "register_prblm_builder_menu_item"):
            self.assertIn(hook, text)


class VersionNoteTests(TestCase):
    def test_code_version_matches_the_package(self):
        import prblm_builder
        meta = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
        self.assertEqual(prblm_builder.__version__, meta["version"])

    def test_shown_in_the_page_builder_menu(self):
        import prblm_builder
        self.client.force_login(get_user_model().objects.create_superuser("vn", "vn@example.com", "pw"))
        html = self.client.get(reverse("wagtailadmin_home")).content.decode()
        self.assertIn(f"prblm-builder v{prblm_builder.__version__}", html)
        self.assertNotIn("pb-version", self.client.get(reverse("prblm_builder:demo")).content.decode())


class CompatibilityTests(TestCase):
    def test_migrations_depend_only_on_old_wagtailcore(self):
        """A migration made with the newest Wagtail must not depend on a wagtailcore
        migration older Wagtail doesn't have (lower it by hand before releasing)."""
        found = 0
        for path in list((ROOT / "prblm_builder").rglob("migrations/0*.py")):
            text = path.read_text()
            for number in re.findall(r"\('wagtailcore', '(\d{4})_", text):
                found += 1
                self.assertLessEqual(int(number), OLDEST_WAGTAILCORE, f"{path.name} depends on wagtailcore {number}")
            self.assertNotIn("to=settings.WAGTAIL_PAGE_MODEL", text, path.name)
        self.assertTrue(found)

    def test_mixin_is_a_no_op_without_the_settings_area(self):
        class Promo(mixins.BuilderSettingsMixin, blocks.StructBlock):
            title = blocks.CharBlock()
            background = blocks.CharBlock()

            class Meta:
                builder_settings = ["background"]

        block = Promo()
        with mock.patch.object(mixins, "BlockGroup", None), \
                mock.patch.object(blocks.StructBlock, "get_form_layout", create=True, return_value="wagtail's"):
            self.assertEqual(block.get_form_layout(), "wagtail's")

    def test_one_supported_range(self):
        toml = (ROOT / "pyproject.toml").read_text()
        self.assertIn('"wagtail>=7.0,<9"', toml)
        self.assertNotIn('"Django>=', toml)


class PublicApiTests(TestCase):
    def test_public_names_still_import(self):
        from prblm_builder.blocks import builder_blocks
        from prblm_builder.forms import LayoutBuilderForm
        from prblm_builder.mixins import BuilderSettingsMixin
        from prblm_builder.panels import LayoutBuilderPanel as Panel
        self.assertTrue(callable(builder_blocks))
        self.assertTrue(issubclass(Panel, object) and LayoutBuilderForm and BuilderSettingsMixin)
