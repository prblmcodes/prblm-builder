from django.db import models
from wagtail import blocks
from wagtail.admin.panels import FieldPanel, MultiFieldPanel
from wagtail.fields import StreamField
from wagtail.images.blocks import ImageChooserBlock
from wagtail.models import Page

from prblm_builder.blocks import builder_blocks

from .blocks import SettingsBannerBlock


class LinkBlock(blocks.StructBlock):
    """A reusable link fragment — used inside other blocks and in the footer snippet,
    never as a page section."""
    text = blocks.CharBlock()
    url = blocks.URLBlock(required=False)

    class Meta:
        template = "testapp/blocks/link.html"


class StandardPage(Page):
    """A typical block-based page — the plugin should attach to it with no wiring."""

    body = StreamField([
        ("rich_text", blocks.RichTextBlock(template="testapp/blocks/rich_text.html")),
        ("heading", blocks.CharBlock(template="testapp/blocks/heading.html")),
        ("hero", blocks.StructBlock([
            ("title", blocks.CharBlock()),
            ("text", blocks.TextBlock(required=False)),
            ("image", ImageChooserBlock(required=False)),
            ("cta", LinkBlock(required=False)),
        ], template="testapp/blocks/hero.html")),
        # Opted out of the builder via its own Meta.
        ("internal_note", blocks.CharBlock(template="testapp/blocks/heading.html", builder=False)),
        # Can't be previewed: errors / shows nothing.
        ("broken", blocks.CharBlock(template="testapp/blocks/broken.html")),
        ("spacer", blocks.CharBlock(template="testapp/blocks/spacer.html", required=False)),
        # Uses Wagtail's own block-preview options (preview_value + description).
        ("promo", blocks.StructBlock(
            [("title", blocks.CharBlock()), ("text", blocks.TextBlock(required=False))],
            template="testapp/blocks/promo.html",
            preview_value={"title": "Preview promo title", "text": "From preview_value"},
            description="A promo band with a title and text.")),
        ("banner", SettingsBannerBlock()),
    ], blank=True)

    content_panels = Page.content_panels + [FieldPanel("body")]


class FooterSettings(models.Model):
    """A non-page model with a StreamField — its blocks aren't page sections."""

    links = StreamField([("footer_link", LinkBlock())], blank=True)


class BlocksPage(Page):
    """A page made only of the built-in blocks (via the helper), plus one own block."""

    body = StreamField(
        builder_blocks() + [("own_heading", blocks.CharBlock(template="testapp/blocks/heading.html"))],
        blank=True)

    content_panels = Page.content_panels + [FieldPanel("body")]


class RestrictedHome(Page):
    """A home page type that only allows certain children (like many real sites)."""

    subpage_types = ["testapp.StandardPage"]


# 2.1: two page types that give the same name to different blocks (the Block library
# lists both), and page types without the builder (listed with the reason why).
from wagtail.fields import RichTextField  # noqa: E402

from .blocks import HomeHeroBlock, InnerHeroBlock, ProseBlock  # noqa: E402


class ClashHomePage(Page):
    body = StreamField([("hero_section", HomeHeroBlock())], blank=True)
    content_panels = Page.content_panels + [FieldPanel("body")]


class ClashIndexPage(Page):
    body = StreamField([("hero_section", InnerHeroBlock())], blank=True)
    content_panels = Page.content_panels + [FieldPanel("body")]


class RichBodyPage(Page):
    body = RichTextField(blank=True)
    content_panels = Page.content_panels + [FieldPanel("body")]


class HeroOnlyPage(Page):
    hero = StreamField([("hero_section", InnerHeroBlock())], blank=True)
    content_panels = Page.content_panels + [FieldPanel("hero")]


class ShellPage(Page):
    """A page whose template carries the site's look: inline fonts in <head>, a header
    and footer written into the page, and a column around the sections (real-page
    previews, 2.1)."""

    body = StreamField([("prose", ProseBlock()), ("hero_section", HomeHeroBlock())], blank=True)
    content_panels = Page.content_panels + [FieldPanel("body")]


class CanvasEventPage(Page):
    """Listed in PRBLM_BUILDER_PAGE_CANVAS, no StreamField: the page canvas (2.2)."""

    intro = models.TextField(blank=True)
    body = RichTextField(blank=True)
    start = models.DateTimeField(null=True, blank=True)
    location = models.CharField(max_length=100, blank=True)
    image = models.ForeignKey("wagtailimages.Image", null=True, blank=True,
                              on_delete=models.SET_NULL, related_name="+")
    more = models.ForeignKey("wagtailcore.Page", null=True, blank=True,
                             on_delete=models.SET_NULL, related_name="+")
    note = models.CharField(max_length=100, blank=True)

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        MultiFieldPanel([FieldPanel("start"), FieldPanel("location")], heading="When and where"),
        FieldPanel("image"),
        FieldPanel("body"),
        FieldPanel("more"),
        FieldPanel("note"),
    ]


class CanvasMixedPage(Page):
    """Listed in PRBLM_BUILDER_PAGE_CANVAS, a StreamField not named in
    PRBLM_BUILDER_FIELD_NAMES: the builder works on it (2.2)."""

    intro = models.CharField(max_length=100, blank=True)
    hero = StreamField([("prose", ProseBlock())], blank=True)
    content_panels = Page.content_panels + [FieldPanel("intro"), FieldPanel("hero")]
