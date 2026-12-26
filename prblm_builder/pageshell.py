"""Previews inside the real page (``PRBLM_BUILDER_PREVIEW_FROM_PAGE``, 2.1).

Instead of the preview settings (CSS / JS lists, body class, header / footer templates),
a preview takes what a section needs from the site's **real rendered page**:

- the ``<head>``'s stylesheets, ``<style>`` and scripts (fonts inlined with
  ``{% include %}`` included), and the ``<html>`` / ``<body>`` attributes;
- the elements around the StreamField (``<main><div class="container">…``), so a
  section that gets its column from the page template sits in that column — per block
  type, since a template may wrap some blocks differently;
- the site's header and footer, even when they're written into ``base.html``: the
  page's top-level ``<header>`` / ``<footer>``, or ``PRBLM_BUILDER_HEADER_SELECTOR`` /
  ``_FOOTER_SELECTOR``;
- the scripts at the end of ``<body>`` and inline SVG sprites.

The page is rendered once as Wagtail's preview panel would (``make_preview_request``),
with its StreamField replaced by one placeholder per block type, and the result is kept
until the page changes. Which page: the page being edited (its latest draft); for a new
page or the Block library, the newest published page of that type, else a new, empty
page of that type. If rendering fails, previews use the preview settings as before and
the editor / Block library say why (``Shell.error``).
"""
import contextvars
import logging
import threading
import time

from django.utils.safestring import mark_safe

logger = logging.getLogger("prblm_builder")

SLOT_ATTR = "data-prblm-slot"
_SLOTS = contextvars.ContextVar("prblm_builder_shell_slots", default=False)
_LOCK = threading.Lock()
_CACHE = {}
CACHE_SECONDS = 300
CACHE_MAX = 200

# Containers a header / footer of the *page* (not of an article or a card) isn't inside.
_NOT_TOP = {"main", "article", "section", "aside", "header", "footer", "nav", "template"}
_HEAD_SKIP_RELS = {"canonical", "alternate", "manifest", "shortlink", "prev", "next"}


class Shell:
    """What a preview takes from a rendered page. ``error`` is set (and the rest empty)
    when the page couldn't be rendered."""

    def __init__(self, error="", page=None):
        self.error = error
        self.page = page
        self.head = ""              # stylesheets, <style>, scripts from <head>
        self.html_attrs = {}
        self.body_attrs = {}
        self.wrappers = {}          # block type → (opening tags, closing tags)
        self.default_wrapper = ("", "")
        self.header = None          # HTML (with the elements around it), or None
        self.footer = None
        self.body_end = ""          # scripts and SVG sprites from <body>
        self.stylesheets = []       # hrefs of the page's stylesheets (drift note)
        self.above = ""             # the page's own content before / after its sections
        self.below = ""             # (title, intro…; 2.2), without the header / footer

    @property
    def ok(self):
        return not self.error

    def wrap(self, block_type):
        return self.wrappers.get(block_type, self.default_wrapper)


# ----------------------------------------------------------------- which page
def newest_published(model, site=None):
    """The newest published page of ``model`` (on ``site`` when given), or ``None``."""
    try:
        qs = model.objects.live().order_by("-last_published_at", "-pk")
        if site is not None and getattr(site, "root_page_id", None):
            qs = qs.descendant_of(site.root_page, inclusive=True)
        return qs.first()
    except Exception:
        return None


def page_for(page=None, model=None, site=None):
    """``(page, is_real)`` to render: the page itself, else the newest published page of
    ``model``, else a new empty page of ``model`` (``is_real`` False)."""
    if page is not None:
        return page, True
    if model is None:
        return None, False
    found = newest_published(model, site)
    if found is not None:
        try:
            return found.get_latest_revision_as_object() if found.has_unpublished_changes else found, True
        except Exception:
            return found, True
    try:
        return model(title=""), False
    except Exception:
        return None, False


# ----------------------------------------------------------------- public entry point
def get(request, page=None, model=None, site=None):
    """The ``Shell`` for previews of ``page`` (or a new page / library card of ``model``),
    or ``None`` when the real-page mode is off for that page's site."""
    from .sites import config, site_for
    if page is None and model is None:
        return None
    site = site or site_for(page, request)
    conf = config(page, request, site)
    if not conf.get("from_page"):
        return None
    target, _real = page_for(page, model or (type(page) if page is not None else None), site)
    if target is None:
        return Shell(error="There's no page of this type to render.")
    return cached_build(target, request, conf)


def cached_build(page, request, conf=None):
    """``build`` for ``page``, kept until the page changes (or ``CACHE_SECONDS``)."""
    conf = conf or {}
    key = _key(page, conf)
    hit = _CACHE.get(key)
    if hit is not None and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    shell = build(page, request, conf)
    if len(_CACHE) >= CACHE_MAX:
        _CACHE.clear()
    _CACHE[key] = (time.monotonic(), shell)
    return shell


def stylesheet_drift(request, models, conf):
    """Without the real-page mode: ``(page, missing, extra)`` comparing the stylesheets of
    the newest published page of the first of ``models`` that has one with
    ``PRBLM_BUILDER_PREVIEW_CSS`` — ``missing``: on the page, not in previews; ``extra``:
    in previews, not on the page. ``None`` when there's no page to compare with, it can't
    be rendered, or nothing differs."""
    from .previews import asset_urls
    page = None
    for model in models:
        page = newest_published(model)
        if page is not None:
            break
    if page is None:
        return None
    shell = cached_build(page, request, conf)
    if not shell.ok:
        return None
    on_page = {_norm(h): h for h in shell.stylesheets if not _ignored(h)}
    in_settings = {_norm(h): h for h in asset_urls([c for c in conf.get("css", [])
                                                    if not isinstance(c, dict) or c.get("href")])}
    missing = [h for k, h in on_page.items() if k not in in_settings]
    extra = [h for k, h in in_settings.items() if k not in on_page]
    if not missing and not extra:
        return None
    return page, missing, extra


def _norm(href):
    from urllib.parse import urlsplit
    parts = urlsplit(href or "")
    return (parts.netloc + parts.path) if parts.netloc else parts.path


def _ignored(href):
    return any(p in (href or "") for p in ("/prblm_builder/", "/wagtailadmin/"))


def clear_cache():
    _CACHE.clear()


def _key(page, conf):
    revision = getattr(page, "latest_revision_id", None)
    return (type(page).__name__, getattr(page, "pk", None), revision,
            str(getattr(page, "last_published_at", "")), conf.get("header_selector"),
            conf.get("footer_selector"))


# ----------------------------------------------------------------- rendering
def build(page, request, conf=None):
    """Render ``page`` with a placeholder per block type and take it apart (a ``Shell``,
    with ``error`` set if that fails)."""
    from . import registry
    conf = conf or {}
    field_name, stream_block = registry.stream_block_for(type(page))
    try:
        html = _render(page, request, field_name, stream_block)
    except Exception as exc:
        logger.warning("prblm-builder: couldn't render %r for real-page previews", page, exc_info=True)
        detail = str(exc).strip()[:200]
        return Shell(error=f"{type(exc).__name__}{': ' + detail if detail else ''}", page=page)
    try:
        return parse(html, conf.get("header_selector"), conf.get("footer_selector"), page)
    except Exception as exc:
        logger.warning("prblm-builder: couldn't read the rendered page %r", page, exc_info=True)
        return Shell(error=f"{type(exc).__name__} while reading the page", page=page)


def _render(page, request, field_name, stream_block, extra=None):
    """The page's HTML as Wagtail's preview renders it, with its StreamField (if any)
    holding one placeholder section per block type. ``extra``: more request attributes.
    The page's own exception is raised (not Wagtail's "HTTP 500")."""
    import copy
    page = copy.copy(page)           # its StreamField is replaced below: never the caller's
    patched = []
    if stream_block is not None:
        from wagtail.blocks import StreamValue
        items = []
        for name, block in stream_block.child_blocks.items():
            try:
                default = block.get_default()
            except Exception:
                default = None
            items.append((name, default, f"prblm-slot-{name}"))
        setattr(page, field_name, StreamValue(stream_block, items))
        patched = list(stream_block.child_blocks.items())
    import sys

    from django.core.signals import got_request_exception
    caught = []

    def on_error(sender, request=None, **kwargs):     # the page's own error, not "HTTP 500"
        if getattr(request, "prblm_shell", False) and not caught:
            caught.append(sys.exc_info()[1])
    got_request_exception.connect(on_error, weak=False)
    with _LOCK:
        originals = []
        for name, block in patched:
            originals.append((block, block.__dict__.get("render")))
            block.render = _slot_render(block, name)
        token = _SLOTS.set(True)
        try:
            mode = getattr(page, "default_preview_mode", "") or ""
            response = page.make_preview_request(
                original_request=request, preview_mode=mode,
                extra_request_attrs={"is_prblm_preview": True, "prblm_shell": True, **(extra or {})})
        finally:
            _SLOTS.reset(token)
            got_request_exception.disconnect(on_error)
            for block, original in originals:
                if original is None:
                    block.__dict__.pop("render", None)
                else:
                    block.render = original
    if caught and caught[0] is not None:
        raise caught[0]
    status = getattr(response, "status_code", 200)
    if status >= 400:
        raise RuntimeError(f"the page answered with HTTP {status}")
    if status in (301, 302, 303, 307, 308):
        raise RuntimeError("the page redirects instead of rendering")
    content = getattr(response, "content", b"")
    return content.decode(getattr(response, "charset", None) or "utf-8", "replace")


def _slot_render(block, name):
    original = type(block).render.__get__(block)
    marker = mark_safe(f'<template {SLOT_ATTR}="{name}"></template>')

    def render(value, context=None):
        if _SLOTS.get():
            return marker
        return original(value, context)
    return render


# ----------------------------------------------------------------- reading the page
def parse(html, header_selector=None, footer_selector=None, page=None):
    """A ``Shell`` from a rendered page. ``header_selector`` / ``footer_selector``: a CSS
    selector, ``""`` for none, ``None`` to take the page's top-level ``<header>`` /
    ``<footer>``."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    shell = Shell(page=page)
    root, body, head = soup.find("html"), soup.find("body"), soup.find("head")
    if body is None:
        raise ValueError("the page has no <body>")
    for el in soup.select("wagtail-userbar, [data-wagtail-userbar]"):
        el.decompose()
    shell.html_attrs = _attrs(root)
    shell.body_attrs = _attrs(body)
    shell.head, shell.stylesheets = _head(head) if head is not None else ("", [])
    # Where the sections go, per block type.
    slots = body.select(f"template[{SLOT_ATTR}]")
    for slot in slots:
        name = slot.get(SLOT_ATTR)
        if name and name not in shell.wrappers:
            shell.wrappers[name] = _around(slot, body)
    if slots:
        shell.default_wrapper = shell.wrappers.get(slots[0].get(SLOT_ATTR), ("", ""))
    shell.header, header_el = _chrome(body, header_selector, "header", slots)
    shell.footer, footer_el = _chrome(body, footer_selector, "footer", slots)
    shell.body_end = _body_end(body, [header_el, footer_el])
    if slots:
        shell.above = _content_around(html, header_selector, footer_selector, before=True)
        shell.below = _content_around(html, header_selector, footer_selector, before=False)
    return shell


def _content_around(html, header_selector, footer_selector, before):
    """The page's own content before (``before``) or after its sections — e.g. a title and
    an intro the template renders above the StreamField — with the elements around it
    (so it keeps its column), but without the header, footer, scripts and SVG sprites
    (``body_end`` brings those). ``""`` when nothing visible is left."""
    from bs4 import BeautifulSoup

    from .chrome import _blank
    soup = BeautifulSoup(html, "html.parser")
    body = soup.find("body")
    slots = body.select(f"template[{SLOT_ATTR}]") if body is not None else []
    if not slots:
        return ""
    # The header / footer as the previews take them, and the page's own top-level
    # <header> / <footer> too (a header shown from a template setting is still in the page).
    chrome = [_chrome(body, header_selector, "header", slots)[1], _chrome(body, footer_selector, "footer", slots)[1],
              _chrome(body, None, "header", slots)[1], _chrome(body, None, "footer", slots)[1]]
    for el in body.select("wagtail-userbar, [data-wagtail-userbar]"):
        el.decompose()
    edge = slots[0] if before else slots[-1]
    node = edge
    while node is not None and node is not body:
        for sib in list(node.next_siblings if before else node.previous_siblings):
            sib.extract()
        node = node.parent
    edge.extract()
    for el in chrome:
        if el is not None and el.parent is not None:
            el.decompose()
    for el in body.find_all(["script", "noscript", "template"]):
        el.decompose()
    for el in body.find_all("svg", recursive=False):
        el.decompose()
    out = body.decode_contents().strip()
    return out if out and not _blank(out) else ""


def _attrs(el):
    out = {}
    for k, v in (getattr(el, "attrs", None) or {}).items():
        out[k] = " ".join(v) if isinstance(v, (list, tuple)) else (True if v == "" else v)
    return out


def _head(head):
    keep, sheets = [], []
    for el in head.find_all(["link", "style", "script", "noscript", "base"], recursive=False):
        if el.name == "link":
            rels = {r.lower() for r in (el.get("rel") or [])}
            if rels & _HEAD_SKIP_RELS:
                continue
            if "stylesheet" in rels and el.get("href"):
                sheets.append(el.get("href"))
        if el.name == "script" and "/wagtailadmin/" in (el.get("src") or ""):
            continue
        keep.append(str(el))
    return "".join(keep), sheets


def _around(el, body):
    """``(opening tags, closing tags)`` of the elements between ``body`` and ``el``."""
    chain = []
    for parent in el.parents:
        if parent is body or parent is None:
            break
        chain.append(parent)
    chain.reverse()
    opening = "".join(_open_tag(p) for p in chain)
    closing = "".join(f"</{p.name}>" for p in reversed(chain))
    return opening, closing


def _open_tag(el):
    from django.utils.html import escape
    parts = [el.name]
    for k, v in _attrs(el).items():
        parts.append(escape(k) if v is True else f'{escape(k)}="{escape(v)}"')
    return "<" + " ".join(parts) + ">"


def _chrome(body, selector, tag, slots):
    """``(html, element)``: the header / footer with the elements around it, or
    ``(None, None)``."""
    if selector == "":
        el = None
    elif selector:
        el = body.select_one(selector)
    else:
        candidates = [e for e in body.find_all(tag) if _top_level(e, body, slots)]
        el = (candidates[0] if tag == "header" else candidates[-1]) if candidates else None
    if el is None:
        return None, None
    opening, closing = _around(el, body)
    return opening + str(el) + closing, el


def _top_level(el, body, slots):
    for parent in el.parents:
        if parent is body:
            break
        if parent.name in _NOT_TOP:
            return False
    # Never part of the sections themselves.
    return not any(el in s.parents for s in slots)


def _body_end(body, chrome_els):
    """Scripts in ``<body>`` (outside the header / footer, which bring their own) and
    inline SVG sprites (``<svg>`` children of ``<body>``, used by ``<use href="#…">``)."""
    out = []
    for el in body.find_all(["script", "svg"]):
        if el.name == "svg" and el.parent is not body:
            continue
        if any(c is not None and (el is c or c in el.parents) for c in chrome_els):
            continue
        if el.name == "script" and "/wagtailadmin/" in (el.get("src") or ""):
            continue
        if el.find_parent("svg") is not None:
            continue
        out.append(str(el))
    return "".join(out)

