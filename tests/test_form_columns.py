"""Two-column block forms (form-columns.css / .js)."""


from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse


STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


@override_settings(STORAGES=STORAGES)
class FormColumnsTests(TestCase):
    """The layout itself runs in the browser (checked with Playwright); these guard the setup."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("fc", "fc@example.com", "pw"))

    def admin_html(self):
        return self.client.get(reverse("wagtailadmin_home")).content.decode()

    def test_builtin_blocks_always_two_columns(self):
        html = self.admin_html()
        self.assertIn("prblm_builder/form-columns.js", html)
        self.assertIn("prblm_builder/form-columns.css", html)
        self.assertIn('data-site-blocks="0"', html)
        self.assertNotIn("form-columns-site.css", html)

    @override_settings(PRBLM_BUILDER_SITE_BLOCK_COLUMNS=True)
    def test_site_blocks_opt_in(self):
        html = self.admin_html()
        self.assertIn("form-columns-site.css", html)
        self.assertIn('data-site-blocks="1"', html)

    @override_settings(PRBLM_BUILDER_SITE_BLOCK_COLUMNS=False)
    def test_site_blocks_off_keeps_builtins(self):
        html = self.admin_html()
        self.assertIn("prblm_builder/form-columns.css", html)
        self.assertNotIn("form-columns-site.css", html)

    def test_builtin_block_forms_are_marked(self):
        from prblm_builder.blocks.sections.base import LinkBlock
        from prblm_builder.blocks.sections.heroes import HeroBlock
        self.assertIn("pbk-form", HeroBlock().meta.form_classname)
        self.assertIn("pbk-form", LinkBlock().meta.form_classname)


class DialogColumnsTests(TestCase):
    """In the builder's section dialog every block gets two columns, at every level."""

    def css(self, name):
        from pathlib import Path
        import prblm_builder
        return (Path(prblm_builder.__file__).parent / "static" / "prblm_builder" / name).read_text()

    def test_every_block_in_the_dialog_without_a_setting(self):
        css = self.css("form-columns.css")
        for sel in (".pb-edit .struct-block,", ".pb-edit .pb-edit-settings:not([hidden])"):
            self.assertIn(sel, css)
        self.assertIn(".pb-edit .struct-block, .pb-edit [data-block-settings], .pb-edit .pb-edit-settings",
                      self.css("form-columns.js"))

    def test_the_narrow_form_rule_leaves_the_dialog_alone(self):
        # The dialog is ~720px inside: the 720px one-column rule would undo its columns.
        narrow = self.css("form-columns.css").split("@container (max-width: 719px)")[1].split("}")[0]
        self.assertIn(":not(.pb-edit *)", narrow)
        site = self.css("form-columns-site.css").split("@container (max-width: 719px)")[1].split("}")[0]
        self.assertIn(":not(.pb-edit *)", site)


class ThemeFormColumnsTests(TestCase):
    def test_theme_groups_marked_for_two_columns(self):
        from prblm_builder.blocks.models import ThemeSettings
        self.assertTrue(all("pbk-form" in p.classname for p in ThemeSettings.panels))


class ChooserLayoutTests(TestCase):
    """Image fields in the section dialog and built-in blocks' forms: a 100px-wide preview
    (height follows the image, at most 150px) and a one-line title, so big images and long
    filenames stay inside the field (checked in a browser on Wagtail 7.0 and 8.1)."""

    def read(self, name):
        from pathlib import Path
        import prblm_builder
        return (Path(prblm_builder.__file__).parent / "static" / "prblm_builder" / name).read_text()

    def test_fixed_width_preview_and_one_line_title(self):
        css = self.read("form-columns.css")
        self.assertIn(".pb-edit .chooser .chooser__image, .pbk-form .chooser .chooser__image{flex:none;width:100px;height:auto;", css)
        self.assertIn("max-width:100px;max-height:150px;object-fit:contain}", css)
        self.assertIn("white-space:nowrap;overflow:hidden;text-overflow:ellipsis}", css)

    def test_full_title_on_hover(self):
        self.assertIn('closest(".pb-edit .chooser__title, .pbk-form .chooser__title")', self.read("form-columns.js"))

    def test_empty_choosers_keep_wagtails_hidden_row(self):
        # Wagtail hides an empty chooser's chosen-item row (.chooser.blank .chosen); a
        # rule for .chosen without :not(.blank) would win over it (2.0.1 fix).
        css = self.read("form-columns.css")
        self.assertIn(".pb-edit .chooser:not(.blank) .chosen, .pbk-form .chooser:not(.blank) .chosen{display:flex", css)
        self.assertNotIn(".pb-edit .chooser .chosen,", css)
