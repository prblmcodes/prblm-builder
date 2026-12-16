"""Preview frames, trimming for display, and "Not edited yet" detection.

Demo content itself is built by ``demo.py``.
"""
import json
import re

from django.templatetags.static import static
from wagtail import blocks
from wagtail.images.blocks import ImageBlock

from . import settings as cfg

DEMO_RICHTEXT_WORDS = 80   # rich text shown in previews, trimmed to this many words
DEMO_TEXT_CHARS = 360      # plain long-text fields, trimmed to this many characters


def _trim_text(s, is_html):
    from django.utils.text import Truncator
    s = s or ""
    if is_html:
        return Truncator(s).words(DEMO_RICHTEXT_WORDS, html=True, truncate=" …")
    if len(s) > DEMO_TEXT_CHARS:
        return Truncator(s).chars(DEMO_TEXT_CHARS, truncate="…")
    return s


def _trim_walk(block, value):
    if isinstance(block, ImageBlock):       # a StructBlock whose value is an Image
        return value
    if isinstance(block, blocks.StructBlock):
        out = {}
        for cname, child in block.child_blocks.items():
            try:
                cv = value[cname]
            except Exception:
                cv = None
            out[cname] = _trim_walk(child, cv)
        return out
    if isinstance(block, blocks.ListBlock):
        return [_trim_walk(block.child_block, v) for v in (value or [])]
    if isinstance(block, blocks.StreamBlock):
        out = []
        for bound in (value or []):
            try:
                out.append((bound.block_type, _trim_walk(bound.block, bound.value)))
            except Exception:
                continue
        return out
    if isinstance(block, blocks.RichTextBlock):
        src = getattr(value, "source", None)
        return _trim_text(src if src is not None else str(value or ""), True)
    if isinstance(block, (blocks.CharBlock, blocks.TextBlock)):
        return _trim_text(str(value or ""), False)
    return value


def trim_for_demo(block, value):
    """A copy of a demo value with long rich-text / text fields shortened (with an
    ellipsis) so the Block library and canvas stay elegant. Display only — it never
    touches stored content, and non-text values (images, pages) pass through."""
    try:
        return block.normalize(_trim_walk(block, value))
    except Exception:
        return value


def _strip_ids(data):
    """Drop the ``id`` Wagtail gives each list/stream item: it's freshly generated every
    time content is prepared for saving, so it must not count when comparing content."""
    if isinstance(data, list):
        return [_strip_ids(d) for d in data]
    if isinstance(data, dict):
        if "type" in data and "value" in data:
            return {k: _strip_ids(v) for k, v in data.items() if k != "id"}
        return {k: _strip_ids(v) for k, v in data.items()}
    return data


_BLOCK_KEY = re.compile(r'\s+data-block-key="[^"]*"')


def _canon(data):
    """Content as compared by "Not edited yet": list/stream item ids dropped, empty text
    as ``""`` whether stored as ``None`` or ``""``, and rich text without the
    ``data-block-key`` attributes Wagtail's editor adds on save. (Saving a page through
    the editor changes these without anyone editing anything.)"""
    data = _strip_ids(data)
    if isinstance(data, list):
        return [_canon(d) for d in data]
    if isinstance(data, dict):
        return {k: _canon(v) for k, v in data.items()}
    if data is None:
        return ""
    if isinstance(data, str):
        return _BLOCK_KEY.sub("", data)
    return data


def _prep(block, value):
    try:
        return _canon(block.get_prep_value(value))
    except Exception:
        return None


def _content(block, data):
    """Canonical content for comparing: ⚙ settings left out (changing background or anchor
    doesn't "edit" a section)."""
    from .mixins import builder_setting_names
    skip = set(builder_setting_names(block))
    data = _canon(data)
    if skip and isinstance(data, dict):
        return {k: v for k, v in data.items() if k not in skip}
    return data


_DEFAULTS = {}


def matches_default(block, name, stored_prep):
    """Does a section without a seeded-section record (e.g. added before the plugin kept
    them) still hold exactly the block's default or its ``preview_value``? Then nobody has
    filled it in."""
    if stored_prep is None:
        return False
    from .registry import block_key
    key = block_key(name, block)
    if key not in _DEFAULTS:
        cands = [_prep(block, block.get_default())]
        preview = explicit_preview_value(block)
        if preview is not None:
            cands.append(_prep(block, preview))
        _DEFAULTS[key] = [_content(block, c) for c in cands if c is not None]
    return _content(block, stored_prep) in _DEFAULTS[key]


def is_unedited(block, name, stored_prep, page_id=None, section_id=None, record=None):
    """True if a stored section still holds the demo content it was seeded with — i.e. an
    editor hasn't changed it yet. Sections the plugin filled are recorded
    (``SeededSection``; pass ``record`` — ``(hash, field hashes)`` — when it's already
    loaded): their content is compared with the recorded hash. Others (e.g. added by code)
    count as unedited while they still equal the block's default or ``preview_value``."""
    if stored_prep is None:
        return False
    from . import demo
    if record is None:
        record = demo.seeded_record(section_id)
    if record is not None:
        return demo.content_hash(block, stored_prep) == record[0]
    return matches_default(block, name, stored_prep)


def explicit_preview_value(block):
    """The block's own Wagtail ``preview_value`` (Wagtail 6.4+ block previews), or ``None``
    when the developer didn't set one. (Wagtail itself falls back to ``default``; we only
    want the value someone chose on purpose.)"""
    if not hasattr(block.meta, "preview_value"):
        return None
    try:
        return block.get_preview_value()
    except Exception:
        return None


def _url(path):
    return path if path.startswith(("http://", "https://", "//", "/")) else static(path)


def asset_urls(items):
    """URLs for ``PRBLM_BUILDER_PREVIEW_CSS`` / ``_JS`` entries: full URLs as given, static
    paths as root-relative ``/static/…``. Never absolute with the request's host: Wagtail's
    preview renders with a fake request using the Site's hostname / port, which isn't
    necessarily the address the editor is browsing (the files would fail to load)."""
    out = []
    for it in items:
        if isinstance(it, dict):
            src = it.get("href") or it.get("src")
            if src:
                out.append(_url(src))
        elif it:
            out.append(_url(str(it)))
    return out


_BOOL_ATTRS = {"defer", "async", "nomodule"}
_SCRIPT_ATTRS = ("type", "integrity", "crossorigin", "referrerpolicy", "nonce", "id")
_LINK_ATTRS = ("media", "integrity", "crossorigin", "referrerpolicy", "id", "as", "type")


def _attrs(entry, names):
    from django.utils.html import format_html_join
    pairs = [(k, entry[k]) for k in names if entry.get(k) not in (None, "", False)]
    html = format_html_join("", ' {}="{}"', pairs)
    flags = "".join(f" {k}" for k in sorted(_BOOL_ATTRS) if entry.get(k) is True)
    return str(html) + flags


def css_tags(items, request=None, page=None):
    """``<link>`` / ``<style>`` tags for ``PRBLM_BUILDER_PREVIEW_CSS`` entries. An entry is a
    static path or URL, or a dict: ``{"href": …, "media": "print", "integrity": …,
    "crossorigin": "anonymous"}``, ``{"href": …, "rel": "preload", "as": "font"}``,
    ``{"inline": "body{…}"}`` or ``{"template": "fonts.css.html"}`` — a template of CSS
    (e.g. ``@font-face`` rules using ``{% static %}``), rendered with the request and
    ``page`` and printed inside ``<style>``."""
    from django.utils.html import escape
    out = []
    for it in items:
        if isinstance(it, dict):
            if it.get("inline"):
                out.append(f"<style>{it['inline']}</style>")
                continue
            if it.get("template"):
                out.append(_template_css(it["template"], request, page, it.get("media")))
                continue
            href = it.get("href") or it.get("src")
            if not href:
                continue
            rel = escape(it.get("rel") or "stylesheet")
            out.append(f'<link rel="{rel}" href="{escape(_url(href))}"{_attrs(it, _LINK_ATTRS)}>')
        elif it:
            out.append(f'<link rel="stylesheet" href="{escape(_url(str(it)))}">')
    return "".join(out)


def _template_css(name, request=None, page=None, media=None):
    """A ``{"template": …}`` CSS entry: the template rendered (with the request's context
    processors) inside ``<style>``. A template that fails is left out and logged, so one
    bad entry never breaks a preview."""
    import logging

    from django.template.loader import render_to_string
    from django.utils.html import escape
    try:
        css = render_to_string(name, {"page": page, "self": page, "prblm_preview": True},
                               request=request)
    except Exception:
        logging.getLogger("prblm_builder").warning(
            "prblm-builder: couldn't render the CSS template %r", name, exc_info=True)
        return ""
    # A template may hold its own <style> element (it's often included as one in base.html).
    css = re.sub(r"</?style\b[^>]*>", "", css, flags=re.I).strip()
    css = css.replace("</", "<\\/")        # can't close the <style> element early
    attr = f' media="{escape(media)}"' if media else ""
    return f"<style{attr}>{css}</style>"


def js_tags(items):
    """``<script>`` tags for ``PRBLM_BUILDER_PREVIEW_JS`` entries, in list order (= load
    order). An entry is a static path or URL, or a dict: ``{"src": …, "defer": True,
    "type": "module", "integrity": …, "crossorigin": "anonymous"}``, ``{"inline": "…"}``
    (runs in place — e.g. config a library needs first) or ``{"importmap": {…}}``."""
    from django.utils.html import escape
    out = []
    for it in items:
        if isinstance(it, dict):
            if it.get("importmap"):
                out.append('<script type="importmap">' + json.dumps(it["importmap"]) + "</script>")
            elif it.get("inline"):
                kind = f' type="{escape(it["type"])}"' if it.get("type") else ""
                out.append(f"<script{kind}>{it['inline']}</script>")
            elif it.get("src"):
                out.append(f'<script src="{escape(_url(it["src"]))}"{_attrs(it, _SCRIPT_ATTRS)}></script>')
        elif it:
            out.append(f'<script src="{escape(_url(str(it)))}"></script>')
    return "".join(out)


def _strip_lazy(html):
    # Previews are scaled/offscreen, so lazy images never enter the frame's viewport and
    # would load partially — then the measured height is wrong (the section shows as a
    # thin stripe). Strip loading="lazy" so every image loads eagerly: the iframe's load
    # event waits for them, so the height is correct in a single measure.
    return re.sub(r'\sloading=(["\'])lazy\1', " ", str(html))


# Marks where the section starts and ends inside a site's own preview template, so the
# canvas measures just the section (not the template's wrappers or padding).
SECTION_START = "<template data-prblm-start></template>"
SECTION_END = "<template data-prblm-end></template>"


CANVAS_CLASS = "prblm-canvas"
# PRBLM_BUILDER_REDUCE_MOTION: animations / transitions finish at once in previews.
MOTION_CSS = (".prblm-canvas *,.prblm-canvas *::before,.prblm-canvas *::after{"
              "animation-duration:0s!important;animation-delay:0s!important;"
              "animation-iteration-count:1!important;transition-duration:0s!important;"
              "transition-delay:0s!important}.prblm-canvas{scroll-behavior:auto!important}")


def attrs_html(attrs):
    """`` name="value"`` pairs for a tag, escaped (``True`` → a bare attribute)."""
    from django.utils.html import escape
    out = []
    for name, value in (attrs or {}).items():
        name = str(name).strip()
        if not name or not re.fullmatch(r"[A-Za-z_:@][\w:.@-]*", name) or value in (None, False):
            continue
        out.append(f" {escape(name)}" if value is True else f' {escape(name)}="{escape(value)}"')
    return "".join(out)


# Previews are pictures: a click on a link (or a form submit) must not load another page
# inside the frame. Only the default action is stopped, so script buttons (Alpine @click,
# accordions, tabs) keep working and hovering still shows the address.
INERT_LINKS_JS = ('<script>(function(){function stop(e){var a=e.target&&e.target.closest&&'
                  'e.target.closest("a[href],area[href]");if(a)e.preventDefault();}'
                  'document.addEventListener("click",stop,true);'
                  'document.addEventListener("auxclick",stop,true);'
                  'document.addEventListener("submit",function(e){e.preventDefault();},true);'
                  '})();</script>')


def _canvas_head():
    """What every preview gets: inert links, and instant animations (the ``prblm-canvas``
    marker itself is added by the caller)."""
    style = f"<style>{MOTION_CSS}</style>" if cfg.reduce_motion() else ""
    return INERT_LINKS_JS + style


def shell_frame(block_html, shell, block_type=None):
    """A preview page made from the site's real page (``PRBLM_BUILDER_PREVIEW_FROM_PAGE``;
    ``shell`` from ``pageshell.get``): its <head>, <html> / <body> attributes, the
    elements the page puts around a section of ``block_type`` (none for a header /
    footer, which bring their own), and the scripts at the end of its <body>."""
    from django.utils.html import escape
    html_attrs = dict(shell.html_attrs)
    html_class = " ".join(x for x in (CANVAS_CLASS, str(html_attrs.pop("class", "") or "")) if x)
    opening, closing = shell.wrap(block_type) if block_type else ("", "")
    return "".join([
        f'<!doctype html><html class="{escape(html_class)}"{attrs_html(html_attrs)}><head>'
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        shell.head,
        _canvas_head(),
        "<style>html,body{margin:0;height:auto!important;min-height:0!important}</style>",
        f"</head><body{attrs_html(shell.body_attrs)}>",
        opening, SECTION_START, _strip_lazy(block_html), SECTION_END, closing,
        _strip_lazy(shell.body_end),
        "</body></html>",
    ])


def frame(block_html, request, page=None, site=None, shell=None, block_type=None):
    """A whole HTML page showing one section (or header/footer) for a preview iframe.

    With ``shell`` (the real page, ``PRBLM_BUILDER_PREVIEW_FROM_PAGE``) the section sits
    in the site's rendered page — see ``shell_frame``. With
    ``PRBLM_BUILDER_PREVIEW_TEMPLATE`` (or a site's ``template``) the section is rendered
    inside the site's own template, so it gets the site's real <head>, <body>
    attributes, inline scripts and wrappers. Otherwise a plain page with the configured
    CSS / JS and body class."""
    from django.template.loader import render_to_string
    from django.utils.safestring import mark_safe

    from .sites import config
    if shell is not None and shell.ok:
        return shell_frame(block_html, shell, block_type)
    conf = config(page, request, site)
    section = _strip_lazy(block_html)
    if conf["template"]:
        # The site's template owns <html>/<body>: mark the document from inside the section
        # (runs before the section and before the site's DOMContentLoaded scripts).
        marker = (f'<script>document.documentElement.classList.add("{CANVAS_CLASS}")</script>'
                  + _canvas_head())
        ctx = {"page": page, "self": page, "request": request, "prblm_preview": True,
               "prblm_canvas_class": CANVAS_CLASS,
               "prblm_section": mark_safe(marker + SECTION_START + section + SECTION_END)}
        return _strip_lazy(render_to_string(conf["template"], ctx, request=request))
    from django.utils.html import escape
    html_attrs = dict(conf["html_attrs"])
    html_class = " ".join(x for x in (CANVAS_CLASS, str(html_attrs.pop("class", "") or "")) if x)
    parts = [
        f'<!doctype html><html class="{escape(html_class)}"{attrs_html(html_attrs)}><head>'
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        css_tags(conf["css"], request, page),
        _canvas_head(),
        # No body padding: on the builder canvas sections stack flush, like a real page.
        # Height auto: the frame keeps a tall viewport (for vh sizes), and a site rule like
        # `html, body {height: 100%}` would otherwise make every section that tall.
        "<style>html,body{margin:0;background:#fff;height:auto!important;"
        "min-height:0!important}</style>",
        f'</head><body class="{escape(conf["body_class"])}"{attrs_html(conf["body_attrs"])}>',
        section,
        js_tags(conf["js"]),
        "</body></html>",
    ]
    return "".join(parts)
