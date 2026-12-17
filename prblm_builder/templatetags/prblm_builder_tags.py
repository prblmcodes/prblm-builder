"""Template tags for the builder's own pages (the canvas, the Block library)."""
from django import template
from django.templatetags.static import static

from ..assets import version

register = template.Library()


@register.simple_tag
def prblm_static(path):
    """``{% static %}`` plus ``?v=<plugin version>``, so browsers load the new file after
    an upgrade instead of a cached old one."""
    return f"{static(path)}?v={version()}"


class FieldNode(template.Node):
    def __init__(self, obj, name, nodelist):
        self.obj, self.name, self.nodelist = obj, name, nodelist

    def render(self, context):
        from django.utils.html import format_html
        from django.utils.safestring import mark_safe

        from ..pagecanvas import FIELD_ATTR, FIELD_TAG
        inner = self.nodelist.render(context)
        request = context.get("request")
        if not getattr(request, "prblm_canvas", False):
            return inner
        obj = self.obj.resolve(context)
        page = context.get("page") or context.get("self")
        same = obj is page or (getattr(obj, "pk", None) is not None and
                               getattr(obj, "pk", None) == getattr(page, "pk", object()))
        if not same:                                    # e.g. another page in a listing
            return inner
        name = self.name.resolve(context)
        return format_html('<{} {}="{}" style="display:contents">{}</{}>',
                           mark_safe(FIELD_TAG), mark_safe(FIELD_ATTR), name, mark_safe(inner),
                           mark_safe(FIELD_TAG))


@register.tag
def prblm_field(parser, token):
    """``{% prblm_field page "start_time" %}…{% endprblm_field %}``: on the page canvas
    (``PRBLM_BUILDER_PAGE_CANVAS``), clicking what's inside opens the page's
    ``start_time`` field. Optional — the canvas finds most fields by their value. Renders
    just its content everywhere else (the live site, Wagtail's preview, other pages)."""
    bits = token.split_contents()
    if len(bits) != 3:
        raise template.TemplateSyntaxError(
            '{% prblm_field %} takes a page and a field name: {% prblm_field page "start_time" %}')
    nodelist = parser.parse(("endprblm_field",))
    parser.delete_first_token()
    return FieldNode(parser.compile_filter(bits[1]), parser.compile_filter(bits[2]), nodelist)
