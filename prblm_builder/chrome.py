"""The site header/footer shown around the builder canvas.

Resolution order for a page (``kind`` is "header" or "footer"):

1. ``prblm_builder_chrome_for_page`` hooks — an app that owns the page type decides
   outright (return a string, ``""`` meaning "none"); return ``None`` for "not mine".
   Wrap the HTML in ``Shared(html, template=...)`` when it's the site's shared
   header/footer (the Page tab then says so). The optional blocks app uses this hook for
   its Builder page.
2. The site's own template: ``PRBLM_BUILDER_HEADER_TEMPLATE`` / ``_FOOTER_TEMPLATE`` — one
   template, or several by name (``{"Main": "site/header.html", "Campaign": …}``, 2.2).
   With several, the canvas uses the one the site-default Header points to (blocks app,
   ``PICK_HOOK``), else the first.
3. With ``PRBLM_BUILDER_PREVIEW_FROM_PAGE``: the header/footer of the site's real rendered
   page (``PRBLM_BUILDER_HEADER_SELECTOR`` / ``_FOOTER_SELECTOR``, else its top-level
   ``<header>`` / ``<footer>``) — see ``pageshell``.
4. ``prblm_builder_chrome`` hooks — a fallback (the blocks app's site-default header/footer).
"""
import logging

from django.template.loader import render_to_string
from django.utils.safestring import SafeString
from wagtail import hooks

logger = logging.getLogger("prblm_builder")


PAGE_HOOK = "prblm_builder_chrome_for_page"


class Shared(SafeString):
    """What a ``prblm_builder_chrome_for_page`` hook returns when the header/footer it
    gives is the site's shared one (the same on other pages), not built into the page::

        return Shared(render_to_string("includes/header.html", {...}, request=request),
                      template="includes/header.html")

    The canvas shows the HTML as usual; the builder's Page tab tells editors it's the
    site's shared header/footer (naming ``template`` for developers) instead of the
    neutral note a plain string gets. Like any hook result, the HTML is trusted."""

    def __new__(cls, html="", template=""):
        obj = super().__new__(cls, str(html or ""))
        obj.template = template or ""
        return obj
DEFAULT_HOOK = "prblm_builder_chrome"
# Internal (not a public hook): the blocks app names which registered template the
# site-default Header / Footer points to — ``fn(kind, paths) -> path or None``.
PICK_HOOK = "_prblm_builder_pick_site_template"


def templates(kind, page=None, request=None):
    """The site's own header/footer templates for this page's site, in order:
    ``[(name, path), …]`` — ``name`` is ``""`` for the one-template form of the setting.
    ``[]`` when none is registered."""
    from .sites import config
    return _as_list(config(page, request)[f"{kind}_template"])


def _as_list(value):
    if not value:
        return []
    if isinstance(value, dict):
        return [(str(k), str(v)) for k, v in value.items() if v]
    if isinstance(value, (list, tuple)):
        return [(str(k), str(v)) for k, v in value if v]
    return [("", str(value))]


def all_templates(kind):
    """Every registered header/footer template — the global setting's, then each
    ``PRBLM_BUILDER_PREVIEW_SITES`` entry's — without repeats: ``[(name, path), …]``."""
    from . import settings as cfg
    found = _as_list(cfg.header_template() if kind == "header" else cfg.footer_template())
    for entry in (cfg.preview_sites() or {}).values():
        if isinstance(entry, dict):
            found += _as_list(entry.get(f"{kind}_template"))
    out, seen = [], set()
    for name, path in found:
        if path not in seen:
            seen.add(path)
            out.append((name, path))
    return out


def is_registered(kind, path, page=None, request=None):
    """Whether ``path`` is one of the registered header/footer templates (only those are
    ever rendered from a choice or a URL)."""
    return bool(path) and (any(p == path for _n, p in templates(kind, page, request))
                           or any(p == path for _n, p in all_templates(kind)))


def template_label(kind, path, page=None, request=None):
    """The name a registered template has in the setting (``""`` for the single form)."""
    return next((n for n, p in templates(kind, page, request) if p == path), "")


def template_name(kind, page=None, request=None):
    """The site's own header/footer template the canvas uses for this page's site (``""``
    if none): with several, the one the site-default Header / Footer points to, else the
    first."""
    found = templates(kind, page, request)
    if not found:
        return ""
    paths = [p for _n, p in found]
    if len(paths) > 1:
        for fn in hooks.get_hooks(PICK_HOOK):
            try:
                picked = fn(kind, paths)
            except Exception:
                logger.warning("prblm-builder: couldn't read the default %s", kind, exc_info=True)
                picked = None
            if picked in paths:
                return picked
    return paths[0]


def render_template(path, request, page=None):
    """A header/footer template rendered with the page as context."""
    ctx = {"page": page, "self": page} if page is not None else {}
    return render_to_string(path, ctx, request=request)  # request → context processors


def template_html(kind, request, page=None, path=None):
    """The site's own header/footer template, rendered (``""`` if not configured).
    ``path``: one of the registered templates (others are ignored)."""
    tmpl = path if path and is_registered(kind, path, page, request) else template_name(kind, page, request)
    if not tmpl:
        return ""
    return render_template(tmpl, request, page)


def html(kind, request, page=None, model=None):
    """HTML of the header/footer for ``page`` (or, for a new unsaved page, its ``model``)."""
    for fn in hooks.get_hooks(PAGE_HOOK):
        try:
            result = fn(kind, request, page, model)
        except Exception:
            logger.warning("prblm-builder: a %s hook failed", PAGE_HOOK, exc_info=True)
            result = None
        if result is not None:
            return result
    out = template_html(kind, request, page)
    if out:
        return out
    live = from_page(kind, request, page, model)
    if live:
        return live
    for fn in hooks.get_hooks(DEFAULT_HOOK):
        try:
            result = fn(kind, request, page)
        except Exception:
            logger.warning("prblm-builder: a %s hook failed", DEFAULT_HOOK, exc_info=True)
            result = ""
        if result:
            return result
    return ""


def from_page(kind, request, page=None, model=None):
    """The header/footer taken from the site's real page (``PRBLM_BUILDER_PREVIEW_FROM_PAGE``),
    or ``""`` (mode off, nothing found, or the page couldn't be rendered)."""
    from . import pageshell
    try:
        shell = pageshell.get(request, page, model)
    except Exception:
        logger.warning("prblm-builder: couldn't read the page's %s", kind, exc_info=True)
        return ""
    if shell is None or not shell.ok:
        return ""
    part = getattr(shell, kind, None)
    return SafeString(part) if part and not _blank(part) else ""


def _blank(html):
    import re

    from django.utils.html import strip_tags
    html = str(html or "")
    return not strip_tags(html).strip() and not re.search(
        r"<(img|picture|svg|video|iframe|canvas|object|embed|hr)\b", html, re.I)


def source(kind, request, page=None, model=None):
    """Where the canvas's header/footer for ``page`` comes from, in the same order as
    ``html()``: ``("page", shows)`` — the page type's own code (a
    ``prblm_builder_chrome_for_page`` hook; ``shows`` False when it returns nothing);
    ``("shared", template)`` — such a hook returned ``Shared(...)``: the site's shared one;
    ``("template", name)`` — the site's own template; ``("live", selector)`` — taken from
    the site's real page (``selector`` ``""`` when guessed); ``("default", None)`` — a fallback
    hook (the built-in blocks' site-default header/footer); ``("none", None)``."""
    for fn in hooks.get_hooks(PAGE_HOOK):
        try:
            result = fn(kind, request, page, model)
        except Exception:
            logger.warning("prblm-builder: a %s hook failed", PAGE_HOOK, exc_info=True)
            result = None
        if result is not None:
            if isinstance(result, Shared) and not _blank(result):
                return "shared", result.template
            return "page", not _blank(result)
    tmpl = template_name(kind, page, request)
    if tmpl:
        return "template", tmpl
    if from_page(kind, request, page, model):
        from .sites import config
        return "live", config(page, request)[f"{kind}_selector"] or ""
    for fn in hooks.get_hooks(DEFAULT_HOOK):
        try:
            result = fn(kind, request, page)
        except Exception:
            logger.warning("prblm-builder: a %s hook failed", DEFAULT_HOOK, exc_info=True)
            result = ""
        if result and not _blank(result):
            return "default", None
    return "none", None
