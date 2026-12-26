"""Admin views of the built-in blocks app."""
import logging

from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_POST

logger = logging.getLogger("prblm_builder")


@require_POST
@xframe_options_sameorigin
def chrome_preview(request, kind):
    """The live preview of a Header / Footer form (2.2, ``panels.ChromePreviewPanel``): the
    form's current, unsaved ``content-*`` fields rendered as the site shows them — or, for
    one that shows a site template (``site_template``), that registered template."""
    from prblm_builder import previews
    from prblm_builder.chrome import is_registered, render_template

    from .models import SiteFooter, SiteHeader
    Model = {"header": SiteHeader, "footer": SiteFooter}.get(kind)
    if Model is None:
        raise Http404("Unknown kind.")
    label = f"{Model._meta.app_label}.%s_{Model._meta.model_name}"
    if not (request.user.has_perm(label % "add") or request.user.has_perm(label % "change")):
        raise PermissionDenied
    # Lets the site's template tags (analytics…) skip themselves, as in the builder.
    request.is_prblm_preview = True
    request.is_preview = True
    html = ""
    template = request.POST.get("site_template") or ""
    try:
        if template:
            if is_registered(kind, template, request=request):
                html = render_template(template, request)
        else:
            stream_block = Model._meta.get_field("content").stream_block
            value = stream_block.value_from_datadict(request.POST, request.FILES, "content")
            child = next(iter(value), None)
            if child is not None:
                html = child.render(context={"request": request, "page": None, "self": None})
    except Exception as exc:
        from django.utils.html import escape
        logger.warning("prblm-builder: couldn't preview a %s", kind, exc_info=True)
        html = (f'<div style="padding:24px;font-family:sans-serif;color:#7a1010;background:#fdecec">'
                f'Preview unavailable: {escape(type(exc).__name__)}</div>')
    return HttpResponse(previews.frame(html, request))
