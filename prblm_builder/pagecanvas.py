"""The page canvas (``PRBLM_BUILDER_PAGE_CANVAS``, 2.1): find, in a rendered page, where each
field of the page shows, so a click there opens that field.

For page types listed in ``PRBLM_BUILDER_PAGE_CANVAS`` that have **no** StreamField, the
editor's first tab shows the whole page (rendered from the unsaved form, like Wagtail's
preview). ``markup`` marks the elements that show a field's value with
``data-prblm-part`` (which panel group to open) and ``data-prblm-label`` (the field's
name, shown on hover). No template changes are needed — the value is looked for:

- text / rich text by its text (whole, or paragraph by paragraph; case-insensitive, so
  ``|upper`` still matches; a text cut by ``truncatewords`` matches by its start);
- images by their file name in ``src`` / ``srcset`` / ``background-image``;
- links (page, document, URL, e-mail) by ``href``;
- dates and times in the site's formats and a few common ones (or ``<time datetime>``);
- other related objects (snippets, categories) by their name.

The site header and footer (``PRBLM_BUILDER_HEADER_SELECTOR`` / ``_FOOTER_SELECTOR``, or
the guess) are left out: a menu item with the page's title isn't the title.

A developer can mark a place exactly with ``{% prblm_field page "start_time" %}…
{% endprblm_field %}`` (``prblm_builder_tags``); a field marked that way isn't looked for.
"""
import os
import re
from urllib.parse import urlparse

PART_ATTR = "data-prblm-part"
LABEL_ATTR = "data-prblm-label"
FIELD_TAG = "prblm-field"
FIELD_ATTR = "data-prblm-field"

MIN_TEXT = 3             # shorter values ("1", "No") would match too much
MIN_PARAGRAPH = 20       # a paragraph of a longer text, matched on its own
MIN_CUT = 15             # the start of a cut text ("A long intro…")
_SKIP = {"script", "style", "template", "noscript", "svg", "head", "title", "iframe"}
_INLINE = {"a", "span", "strong", "em", "b", "i", "small", "mark", "u", "time", "abbr", "bdi", "cite", "q"}
_ELLIPSIS = ("…", "...")


# ------------------------------------------------------------------ the panels
def field_names(panel):
    """The model field names a panel (or panel group) edits — not those of inline lists
    (``InlinePanel``: edited in the Page tab only)."""
    from wagtail.admin.panels import FieldPanel, InlinePanel
    if isinstance(panel, InlinePanel):
        return []
    if isinstance(panel, FieldPanel):
        return [panel.field_name]
    out = []
    for child in getattr(panel, "children", None) or []:
        out += field_names(child)
    return out


def field_label(model, name):
    from django.utils.text import capfirst
    try:
        return str(capfirst(model._meta.get_field(name).verbose_name))
    except Exception:
        return name.replace("_", " ").capitalize()


def parts(panel_children, model):
    """``[{"id", "label", "fields": [(name, label), …]}, …]``: one part per panel of the
    tab (a ``MultiFieldPanel`` is one part holding all its fields)."""
    out = []
    for i, child in enumerate(panel_children):
        names = field_names(child)
        heading = str(getattr(child, "heading", "") or "")
        fields = [(n, field_label(model, n)) for n in names]
        label = heading or (fields[0][1] if len(fields) == 1 else "")
        out.append({"id": str(i), "label": label or "Page fields", "fields": fields})
    return out


# ------------------------------------------------------------------ the values
class Needles:
    """What a field's value looks like in the page."""

    def __init__(self):
        self.texts = []          # an element's whole text is this (case-insensitive)
        self.paragraphs = []     # … or one paragraph of it
        self.contains = []       # an element's text has this in it (dates)
        self.hrefs = []          # an <a>'s href is this (normalised)
        self.href_parts = []     # … or has this in it (documents)
        self.images = []         # an image file name in src / srcset / background
        self.times = []          # a <time datetime> starting with this

    def __bool__(self):
        return any((self.texts, self.paragraphs, self.contains, self.hrefs, self.href_parts,
                    self.images, self.times))


def norm(text):
    return " ".join(str(text or "").split())


def _fold(text):
    return norm(text).casefold()


def _text_needles(n, text):
    text = norm(text)
    if len(text) >= MIN_TEXT:
        n.texts.append(text)


def _rich_text_needles(n, html):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(str(html or ""), "html.parser")
    _text_needles(n, soup.get_text(" "))
    for el in soup.find_all(["p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote"]):
        t = norm(el.get_text(" "))
        if len(t) >= MIN_PARAGRAPH:
            n.paragraphs.append(t)


def _plain_paragraphs(n, text):
    for chunk in re.split(r"\n\s*\n", str(text or "")):
        t = norm(chunk)
        if len(t) >= MIN_PARAGRAPH and t != norm(text):
            n.paragraphs.append(t)


DATE_FORMATS = ("j F Y", "F j, Y", "j M Y", "M j, Y", "d/m/Y", "m/d/Y", "d.m.Y", "Y-m-d",
                "l j F Y", "l, F j, Y", "D j M Y", "j F", "F j", "D j M")
TIME_FORMATS = ("H:i", "G:i", "g:i a", "g:i A", "P", "ga", "g a", "g:iA")


def _date_needles(n, value, kind):
    from django.utils import formats, timezone
    from django.utils.dateformat import format as dj_format
    if kind == "datetime" and timezone.is_aware(value):
        value = timezone.localtime(value)
    out = []
    names = {"date": ("DATE_FORMAT", "SHORT_DATE_FORMAT"),
             "datetime": ("DATETIME_FORMAT", "SHORT_DATETIME_FORMAT", "DATE_FORMAT", "SHORT_DATE_FORMAT"),
             "time": ("TIME_FORMAT",)}[kind]
    for name in names:
        try:
            out.append(formats.date_format(value, name))
        except Exception:
            pass
    own = []
    if kind in ("date", "datetime"):
        own += list(DATE_FORMATS)
    if kind in ("time", "datetime"):
        own += list(TIME_FORMATS)
    for fmt in own:
        try:
            out.append(dj_format(value, fmt))
        except Exception:
            pass
    seen = set()
    for text in out:
        text = norm(text)
        if len(text) >= MIN_TEXT and text.casefold() not in seen:
            seen.add(text.casefold())
            n.contains.append(text)
    try:
        n.times.append(value.isoformat()[:16 if kind != "date" else 10])
    except Exception:
        pass


def _href(url):
    """An href to compare: no scheme / host, no trailing slash."""
    url = str(url or "").strip()
    if not url:
        return ""
    if url.startswith(("mailto:", "tel:")):
        return url.lower()
    p = urlparse(url)
    return (p.path.rstrip("/") or "/") + (("?" + p.query) if p.query else "")


def needles(page, name, request=None):
    """How field ``name``'s current value can show in the page (a ``Needles``)."""
    from django.db import models
    from wagtail.fields import RichTextField
    n = Needles()
    try:
        field = page._meta.get_field(name)
    except Exception:
        return n
    try:
        value = getattr(page, name)
    except Exception:
        return n
    if value is None or value == "":
        return n
    if isinstance(field, models.BooleanField):
        return n
    if isinstance(field, RichTextField):
        _rich_text_needles(n, value)
        return n
    if isinstance(field, models.ForeignKey) or getattr(field, "many_to_one", False):
        return _related_needles(n, value, request)
    if getattr(field, "many_to_many", False) or name == "tags":
        try:
            for obj in value.all():
                _text_needles(n, str(obj))
        except Exception:
            pass
        return n
    if isinstance(field, models.DateTimeField):
        _date_needles(n, value, "datetime")
        return n
    if isinstance(field, models.DateField):
        _date_needles(n, value, "date")
        return n
    if isinstance(field, models.TimeField):
        _date_needles(n, value, "time")
        return n
    if isinstance(field, models.EmailField):
        n.hrefs.append(_href("mailto:" + value))
        _text_needles(n, value)
        return n
    if isinstance(field, models.URLField):
        n.hrefs.append(_href(value))
        _text_needles(n, value)
        return n
    if isinstance(field, models.SlugField):
        return n
    if getattr(field, "choices", None):
        try:
            _text_needles(n, getattr(page, f"get_{name}_display")())
        except Exception:
            pass
        return n
    _text_needles(n, value)
    if isinstance(field, models.TextField):
        _plain_paragraphs(n, value)
    return n


def _related_needles(n, obj, request=None):
    from wagtail.models import Page
    try:
        from wagtail.images.models import AbstractImage
    except Exception:                                   # pragma: no cover
        AbstractImage = ()
    try:
        from wagtail.documents.models import AbstractDocument
    except Exception:                                   # pragma: no cover
        AbstractDocument = ()
    if AbstractImage and isinstance(obj, AbstractImage):
        stem = os.path.splitext(os.path.basename(getattr(obj.file, "name", "") or ""))[0]
        if stem:
            n.images.append("images/" + stem[:24])
        return n
    if AbstractDocument and isinstance(obj, AbstractDocument):
        n.href_parts.append(f"/documents/{obj.pk}/")
        try:
            n.hrefs.append(_href(obj.url))
        except Exception:
            pass
        return n
    if isinstance(obj, Page):
        try:
            url = obj.specific_deferred.get_url(request) if request is not None else obj.url
        except Exception:
            url = getattr(obj, "url", "")
        if url:
            n.hrefs.append(_href(url))
        return n
    _text_needles(n, str(obj))
    return n


# ------------------------------------------------------------------ the page
def _is_text(node):
    from bs4.element import NavigableString, PreformattedString
    return isinstance(node, NavigableString) and not isinstance(node, PreformattedString)


class _Page:
    """The rendered page's elements, their texts, without the header / footer."""

    def __init__(self, body, leave_out):
        self.elements = []
        self.text = {}
        self.leave_out = {id(e) for e in leave_out if e is not None}
        self._walk(body, top=True)

    def _walk(self, el, top=False):
        from bs4.element import Tag
        pieces = []
        for child in el.children:
            if _is_text(child):
                pieces.append(str(child))
            elif isinstance(child, Tag):
                if child.name in _SKIP or id(child) in self.leave_out:
                    continue
                pieces.append(self._walk(child))
        text = norm(" ".join(pieces))
        if not top:
            self.elements.append(el)
            self.text[id(el)] = text
        return text

    def t(self, el):
        return self.text.get(id(el), "")


def _innermost(found):
    """Leave out every element that holds another one found."""
    ids = {id(e) for e in found}
    out = []
    for el in found:
        if not any(id(d) in ids for d in el.find_all(True)):
            out.append(el)
    return out


def _climb(page, el, text):
    """From an inline element up to the block around it that shows just the same text."""
    while el.parent is not None and el.name in _INLINE and page.t(el.parent).casefold() == text:
        el = el.parent
    return el


def _find(page, n):
    found = []
    for text in n.texts + n.paragraphs:
        key = text.casefold()
        hits = [e for e in page.elements if page.t(e).casefold() == key]
        found += [_climb(page, e, key) for e in _innermost(hits)]
        if not hits and len(text) >= MIN_CUT:              # cut by truncatewords / chars
            for e in page.elements:
                t = page.t(e)
                if t.endswith(_ELLIPSIS):
                    start = t.rstrip(".… ").casefold()
                    if len(start) >= MIN_CUT and key.startswith(start):
                        hits.append(e)
            found += _innermost(hits)
    for text in n.contains:
        pattern = re.compile(r"(?<!\w)" + re.escape(text.casefold()) + r"(?!\w)")
        hits = [e for e in page.elements if pattern.search(page.t(e).casefold())]
        found += _innermost(hits)
    for el in page.elements:
        if el.name == "a" and (n.hrefs or n.href_parts):
            href = el.get("href") or ""
            if _href(href) in n.hrefs or any(p in href for p in n.href_parts):
                found.append(el)
        if n.images and (el.name in ("img", "source", "image") or el.get("style")):
            where = " ".join(str(el.get(a) or "") for a in ("src", "srcset", "data-src", "data-srcset", "style", "href"))
            if any(img in where for img in n.images):
                found.append(el.parent if el.name == "source" and el.parent is not None else el)
        if n.times and el.name == "time":
            if any(str(el.get("datetime") or "").startswith(t) for t in n.times):
                found.append(el)
    seen, out = set(), []
    for el in found:
        if id(el) not in seen:
            seen.add(id(el))
            out.append(el)
    return out


def markup(html, page, page_parts, request=None, header_selector=None, footer_selector=None):
    """The rendered page with the places that show a field marked (see the module doc)."""
    from bs4 import BeautifulSoup

    from .pageshell import _chrome
    soup = BeautifulSoup(html, "html.parser")
    for el in soup.select("wagtail-userbar, [data-wagtail-userbar]"):
        el.decompose()
    body = soup.find("body")
    if body is None:
        return str(soup)
    by_field = {}
    for part in page_parts:
        for name, label in part["fields"]:
            by_field.setdefault(name, (part["id"], label))
    # Marked by the developer: {% prblm_field page "name" %}.
    explicit = set()
    for el in body.find_all(FIELD_TAG):
        name = el.get(FIELD_ATTR) or ""
        if name in by_field:
            el[PART_ATTR], el[LABEL_ATTR] = by_field[name]
            explicit.add(name)
        else:
            el.unwrap()                                 # not editable here (e.g. an inline list)
    _, header = _chrome(body, header_selector, "header", [])
    _, footer = _chrome(body, footer_selector, "footer", [])
    rendered = _Page(body, [header, footer])
    for part in page_parts:
        for name, label in part["fields"]:
            if name in explicit:
                continue
            n = needles(page, name, request)
            if not n:
                continue
            for el in _find(rendered, n):
                if el.name in ("body", "html") or el.has_attr(PART_ATTR):
                    continue
                el[PART_ATTR], el[LABEL_ATTR] = part["id"], label
    return str(soup)
