"""Shared helpers for the test suite."""
from django.urls import reverse

from prblm_builder import demo


def editor_url(page):
    """The page's edit view (``page`` or its id): the builder is its Content tab."""
    return reverse("wagtailadmin_pages:edit", args=[getattr(page, "pk", page)])


def add_url(model, parent):
    """The "add page" view for ``model`` under ``parent``."""
    return reverse("wagtailadmin_pages:add",
                   args=[model._meta.app_label, model._meta.model_name, parent.pk])


def editor_html(client, page):
    return client.get(editor_url(page)).content.decode()


def builder_js():
    from django.contrib.staticfiles import finders
    return open(finders.find("prblm_builder/builder.js")).read()


def seed(stream_block, name, section_id):
    """A new section as adding it in the builder and saving makes it: demo content, recorded
    as such ("Not edited yet"). Returns the raw StreamField data (a one-item list)."""
    block = stream_block.child_blocks[name]
    prep = block.get_prep_value(demo.build(block, name)[0])
    demo.record_seeded(section_id, block, prep)
    return [{"type": name, "value": prep, "id": section_id}]


def demo_value(block, name=""):
    """Demo content for a new section of ``block`` (what the builder adds)."""
    return demo.build(block, name)[0]


def config(response):
    """The builder's settings for the page (the ``pb-config`` JSON) from an editor response."""
    return response.context["builder_config"]


def section_post(field, index, block_type, value_fields, section_id="s1"):
    """Edit-form data for one StreamField section (the field names Wagtail's form uses)."""
    p = f"{field}-{index}-"
    data = {p + "type": block_type, p + "deleted": "", p + "order": str(index), p + "id": section_id}
    data.update({p + "value-" + k: v for k, v in value_fields.items()})
    return data
