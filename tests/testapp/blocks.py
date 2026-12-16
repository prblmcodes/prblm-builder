from wagtail import blocks


class NoteBlock(blocks.CharBlock):
    """A site's own block, added to the Builder page via PRBLM_BUILDER_PAGE_EXTRA_BLOCKS."""

    class Meta:
        template = "testapp/blocks/heading.html"
        group = "Site extras"


from prblm_builder.mixins import BuilderSettingsMixin  # noqa: E402


class SettingsBannerBlock(BuilderSettingsMixin, blocks.StructBlock):
    """A site's own block that opts into the ⚙ settings popover."""

    title = blocks.CharBlock(default="Banner title")
    tone = blocks.ChoiceBlock(choices=[("calm", "Calm"), ("loud", "Loud")], default="calm")
    show_border = blocks.BooleanBlock(required=False)

    class Meta:
        template = "testapp/blocks/banner.html"
        builder_settings = ["tone", "show_border", "not_a_field"]


class HomeHeroBlock(blocks.StructBlock):
    """Two different blocks that two page types both call ``hero_section`` (C1, 2.1)."""

    title = blocks.CharBlock(default="Home hero")

    class Meta:
        template = "testapp/blocks/home_hero.html"


class InnerHeroBlock(blocks.StructBlock):
    title = blocks.CharBlock(default="Inner hero")

    class Meta:
        template = "testapp/blocks/inner_hero.html"


class ProseBlock(blocks.StructBlock):
    """A bare section that gets its column from the page template's wrapper."""

    text = blocks.CharBlock(default="Prose text")

    class Meta:
        template = "testapp/blocks/prose.html"
