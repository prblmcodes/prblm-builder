"""Helpers for your own blocks.

``Meta.builder_settings = ["background", "anchor_id"]`` on a StructBlock groups those
fields under "Section settings" when the section is edited in the builder (backgrounds as
colour swatches). Add :class:`BuilderSettingsMixin` to also tuck them into Wagtail's
collapsed "settings" area of the block's form (Wagtail 8.1+)::

    from prblm_builder.mixins import BuilderSettingsMixin

    class PromoBlock(BuilderSettingsMixin, blocks.StructBlock):
        title = blocks.CharBlock()
        background = blocks.ChoiceBlock(choices=[...])

        class Meta:
            builder_settings = ["background"]
"""
from .compat import BlockGroup


def builder_setting_names(block):
    """The fields of ``block`` listed in ``Meta.builder_settings`` that actually exist."""
    names = getattr(getattr(block, "meta", None), "builder_settings", None) or []
    children = getattr(block, "child_blocks", {})
    return [n for n in names if n in children]


class BuilderSettingsMixin:
    """Put ``Meta.builder_settings`` fields in Wagtail's collapsed settings area (Wagtail
    8.1 ``form_layout``), unless the block sets its own ``form_layout``. On older Wagtail
    (no settings area) it does nothing: the fields stay with the block's other fields."""

    def get_form_layout(self):
        if BlockGroup is not None and getattr(self.meta, "form_layout", None) is None:
            names = builder_setting_names(self)
            if names:
                content = [n for n in self.child_blocks if n not in names]
                return BlockGroup(content, settings=names)
        return super().get_form_layout()
