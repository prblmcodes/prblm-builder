"""Introspect a site's page models and StreamField blocks — no site-specific code.

The builder asks the *models* what blocks exist rather than keeping a hand-list,
so it works unchanged on any Wagtail project.
"""
from django.apps import apps as django_apps
from wagtail.fields import StreamField
from wagtail.models import Page

from . import settings as cfg

UNGROUPED = "Other"


def _streamfields(model):
    return [f for f in model._meta.get_fields() if isinstance(f, StreamField)]


def model_label(model):
    """``"app_label.ModelName"`` for a model."""
    return f"{model._meta.app_label}.{model.__name__}"


def listed_for_canvas(model):
    """True if ``PRBLM_BUILDER_PAGE_CANVAS`` names this page type (2.1)."""
    return model_label(model) in cfg.page_canvas()


def target_field_name(model):
    """The StreamField name to build on this model — the first configured name
    (default ``body``) that the model actually has; for a page type listed in
    ``PRBLM_BUILDER_PAGE_CANVAS``, else its first StreamField; else None."""
    streams = [f.name for f in _streamfields(model)]
    for n in cfg.field_names():
        if n in streams:
            return n
    if streams and listed_for_canvas(model):
        return streams[0]
    return None


def page_canvas_models():
    """Page types listed in ``PRBLM_BUILDER_PAGE_CANVAS`` that have no StreamField: they
    get the page canvas (with a StreamField they get the builder instead)."""
    listed = set(cfg.page_canvas())
    if not listed:
        return []
    return [m for m in django_apps.get_models()
            if issubclass(m, Page) and m is not Page and model_label(m) in listed
            and not _streamfields(m)]


def enabled_page_models():
    """Page models the builder operates on: the configured ``PRBLM_BUILDER_PAGE_MODELS``
    list, or (unset) every Page subclass that has a target StreamField."""
    configured = cfg.page_models()
    out = []
    for model in django_apps.get_models():
        if not issubclass(model, Page) or model is Page:
            continue
        if target_field_name(model) is None:
            continue
        label = model_label(model)
        if configured is not None and label not in configured and not listed_for_canvas(model):
            continue
        out.append(model)
    return out


def stream_block_for(model, field_name=None):
    """``(field_name, stream_block)`` for a model's target StreamField, or (None, None)."""
    field_name = field_name or target_field_name(model)
    if field_name is None:
        return None, None
    return field_name, model._meta.get_field(field_name).stream_block


def block_label(name, block):
    return getattr(block.meta, "label", None) or name.replace("_", " ").title()


def block_description(block):
    """The block's Wagtail ``description`` (Wagtail 6.4+; field blocks fall back to their
    help text), or ``""``."""
    try:
        return str(block.get_description() or "")
    except Exception:
        return ""


def _excluded_classes():
    """Block classes named in ``PRBLM_BUILDER_EXCLUDE_BLOCKS`` (dotted paths). A path
    that doesn't import is ignored rather than breaking the admin."""
    from django.utils.module_loading import import_string
    out = []
    for item in cfg.exclude_blocks():
        if "." not in str(item):
            continue
        try:
            out.append(import_string(item))
        except ImportError:
            continue
    return tuple(c for c in out if isinstance(c, type))


def hidden(name, block):
    """True if the project asked to keep this block out of the builder: the block's own
    ``Meta: builder = False``, or ``PRBLM_BUILDER_EXCLUDE_BLOCKS`` (by name or class)."""
    if getattr(block.meta, "builder", True) is False:
        return True
    if name in cfg.exclude_blocks():
        return True
    classes = _excluded_classes()
    return bool(classes) and isinstance(block, classes)


def previewable(name, block):
    """A block worth showing: it has a template of its own, isn't hidden by the
    project, and isn't under an excluded template prefix (e.g. email blocks)."""
    template = getattr(block.meta, "template", None)
    if not template or hidden(name, block):
        return False
    return not template.startswith(cfg.exclude_template_prefixes())


BUILTIN_MODULE = "prblm_builder.blocks"
KIND_BUILTIN = "Built-in blocks"
KIND_SITE = "Your site's blocks"


def is_builtin(block):
    """True for blocks shipped by the plugin's optional ``prblm_builder.blocks`` app."""
    module = type(block).__module__ or ""
    return module == BUILTIN_MODULE or module.startswith(BUILTIN_MODULE + ".")


def designs(block):
    """``(field, [(value, label), …])`` when ``block`` comes in several designs (2.2:
    built-in blocks only, ``Meta.prblm_designs`` names the choice field — the builder and
    the Block library list one entry per design), else ``(None, [])``."""
    field = getattr(getattr(block, "meta", None), "prblm_designs", None)
    if not field or not is_builtin(block):
        return None, []
    child = getattr(block, "child_blocks", {}).get(field)
    choices = getattr(getattr(child, "field", None), "choices", None) or []
    return field, [(str(v), str(lbl)) for v, lbl in choices if v not in ("", None)]


def design_note(block, design):
    """One line about a design (``Meta.prblm_design_notes``), or ``""``."""
    notes = getattr(getattr(block, "meta", None), "prblm_design_notes", None) or {}
    return str(notes.get(design, ""))


def with_design(block, value, design):
    """``value`` (a StructValue) set to ``design`` when the block has designs and it's one
    of them; otherwise unchanged."""
    field, choices = designs(block)
    if field and design and design in {v for v, _l in choices}:
        try:
            value[field] = design
        except Exception:
            pass
    return value


def design_label(label, design_label_):
    """"Header — Centred": a design's entry in the builder and the Block library."""
    return f"{label} — {design_label_}"


def block_key(name, block):
    """What makes two StreamField entries "the same block", across pages: the block's own
    class (``("class", "home.blocks.HeroBlock")``), whatever name each page gives it. Wagtail's
    generic classes (``RichTextBlock``, ``CharBlock``, a plain ``StructBlock`` …) say nothing
    about the content, so those fall back to the name (``("name", "paragraph")``)."""
    cls = type(block)
    module = cls.__module__ or ""
    if module == "wagtail" or module.startswith("wagtail."):
        return ("name", name)
    return ("class", f"{module}.{cls.__qualname__}")


def _group(blocks_iter):
    """``[(group, [(name, block, label), …]), …]`` from an iterable of (name, block)."""
    groups = {}
    for name, block in blocks_iter:
        if not previewable(name, block):
            continue
        g = (getattr(block.meta, "group", "") or "").strip() or UNGROUPED
        groups.setdefault(g, []).append((name, block, block_label(name, block)))
    for v in groups.values():
        v.sort(key=lambda t: t[2].lower())
    ordered = sorted((g for g in groups if g != UNGROUPED), key=str.lower)
    if UNGROUPED in groups:
        ordered.append(UNGROUPED)
    return [(g, groups[g]) for g in ordered]


def order_by_usage(groups, count):
    """``groups`` (from ``_group``) reordered by usage when ``PRBLM_BUILDER_BLOCK_ORDER`` is
    ``"usage"``: blocks in a group most-used first (ties A–Z, unused last), and the groups
    by their blocks' total usage (ties A–Z). ``count(name, block)`` → number of pages."""
    if cfg.block_order() != "usage":
        return groups
    out = []
    for g, items in groups:
        scored = [(count(n, b), n, b, lbl) for n, b, lbl in items]
        scored.sort(key=lambda t: (-t[0], t[3].lower()))
        out.append((sum(t[0] for t in scored), g, [(n, b, lbl) for _c, n, b, lbl in scored]))
    out.sort(key=lambda t: (-t[0], t[1].lower()))
    return [(g, items) for _total, g, items in out]


def grouped_blocks(stream_block):
    """Grouped previewable blocks a single StreamField allows (for the builder palette)."""
    return _group(stream_block.child_blocks.items())


KIND_KEYS = {KIND_BUILTIN: "builtin", KIND_SITE: "site"}
KIND_SHORT = {KIND_BUILTIN: "Built-in", KIND_SITE: "Your site's"}

BACKGROUND_KEYS = {"light", "muted", "dark", "brand"}


def swatch_choices(block):
    """``{field: [choice, …]}`` for the block's ⚙ setting fields (``Meta.builder_settings``)
    whose choices are backgrounds (light / dark / brand…): the section editor shows those
    as colour swatches."""
    from wagtail import blocks as wb

    from .mixins import builder_setting_names

    out = {}
    for name in builder_setting_names(block):
        child = block.child_blocks[name]
        if isinstance(child, wb.ChoiceBlock):
            keys = [str(k) for k, _v in child.field.choices if k not in ("", None)]
            if keys and set(keys) <= BACKGROUND_KEYS:
                out[name] = keys
    return out


def _split_kinds(pairs):
    builtin = [(n, b) for n, b in pairs if is_builtin(b)]
    site = [(n, b) for n, b in pairs if not is_builtin(b)]
    return [(KIND_BUILTIN, builtin), (KIND_SITE, site)]


def palette_sections(stream_block):
    """``[(kind, [(group, [(name, block, label), …]), …]), …]`` for one field's palette —
    built-in blocks first, then the site's own; empty kinds left out."""
    out = []
    for kind, pairs in _split_kinds(list(stream_block.child_blocks.items())):
        groups = _group(pairs)
        if groups:
            out.append((kind, groups))
    return out


def _library_sources():
    """``(model, field_name, stream_block)`` the Block library draws from."""
    if cfg.library_scope() == "all":
        # Every page type's StreamFields — not snippets, settings or menu apps, whose
        # blocks (menu items, links…) aren't page sections.
        for model in django_apps.get_models():
            if not issubclass(model, Page) or model is Page:
                continue
            for field in model._meta.get_fields():
                if isinstance(field, StreamField):
                    yield model, field.name, field.stream_block
        return
    # "builder": exactly what the builder palettes offer — top-level blocks of the
    # builder-enabled page fields. Blocks only used nested inside others (links,
    # buttons, …) or in non-page StreamFields never show up.
    # The site's own page types first, the Builder page last: a site block added to the
    # Builder page under another name is listed under the site's name.
    models = sorted(enabled_page_models(),
                    key=lambda m: m.__module__.startswith(BUILTIN_MODULE))
    for model in models:
        name, stream_block = stream_block_for(model)
        if stream_block is not None:
            yield model, name, stream_block


def library_entries():
    """Every block the Block library lists, one entry per block (``block_key``: its class,
    or its name for Wagtail's generic blocks) — so two different blocks that share a name
    on different page types (``hero_section`` on Home and on a project index) are both
    listed. ``[{"key", "name", "block", "builtin", "models": [(model, name), …],
    "origin", "clash"}]`` in discovery order; ``models`` are the page types whose field
    offers the block (under the name each one gives it); ``clash`` is True when another
    entry of the same kind has the same name."""
    entries, by_key = [], {}
    for model, _field, stream_block in _library_sources():
        for name, block in stream_block.child_blocks.items():
            if not previewable(name, block):
                continue
            key = block_key(name, block)
            entry = by_key.get(key)
            if entry is None:
                entry = by_key[key] = {
                    "key": key, "name": name, "block": block, "builtin": is_builtin(block),
                    "models": [], "clash": False,
                    "origin": f"{model._meta.app_label} · {model._meta.verbose_name}"}
                entries.append(entry)
            if all(m is not model for m, _n in entry["models"]):
                entry["models"].append((model, name))
    same_name = {}
    for e in entries:
        same_name.setdefault((e["name"], e["builtin"]), []).append(e)
    for group in same_name.values():
        if len(group) > 1:
            for e in group:
                e["clash"] = True
    return entries


def entry_id(entry):
    """A unique id for a library entry (card anchors): its name, plus its class when
    another block of the same kind has the same name."""
    from django.utils.text import slugify
    base = ("builtin-" if entry["builtin"] else "") + entry["name"]
    if entry["clash"]:
        base += "--" + slugify(type(entry["block"]).__name__)
    return base


def library_blocks():
    """``{(name, is_builtin): block}`` — the first Block library block of each name (see
    ``library_entries`` for all of them, also blocks that share a name)."""
    out = {}
    for e in library_entries():
        out.setdefault((e["name"], e["builtin"]), e["block"])
    return out


def library_origins():
    """``{(name, is_builtin): "app · Model"}`` — where each Block library entry comes from
    (shown with ``PRBLM_BUILDER_LIBRARY_SCOPE = "all"``, where names repeat across apps)."""
    out = {}
    for e in library_entries():
        out.setdefault((e["name"], e["builtin"]), e["origin"])
    return out


def pages_without_builder():
    """``[(model, reason)]`` for the page types that don't get the builder, with the
    reason for developers (see ``without_builder_reason``), sorted by name."""
    enabled = set(enabled_page_models()) | set(page_canvas_models())
    out = []
    for model in django_apps.get_models():
        if not issubclass(model, Page) or model is Page or model in enabled:
            continue
        out.append((model, without_builder_reason(model)))
    out.sort(key=lambda t: str(t[0]._meta.verbose_name).lower())
    return out


def without_builder_reason(model):
    """Why ``model`` has no builder, in words for developers (``""`` if it has one)."""
    names = cfg.field_names()
    if target_field_name(model) is not None:
        configured = cfg.page_models()
        if configured is not None and model_label(model) not in configured:
            return "it isn't listed in PRBLM_BUILDER_PAGE_MODELS"
        return ""
    from wagtail.fields import RichTextField
    fields = {f.name: f for f in model._meta.get_fields() if getattr(f, "concrete", False)}
    for n in names:
        f = fields.get(n)
        if f is not None:
            kind = "a rich text field" if isinstance(f, RichTextField) else f"a {f.get_internal_type()}"
            return f"its “{n}” field is {kind}, not a StreamField"
    streams = [f.name for f in _streamfields(model)]
    if streams:
        return (f"its StreamField ({', '.join(streams)}) isn't named in "
                f"PRBLM_BUILDER_FIELD_NAMES (now: {', '.join(names)})")
    return "it has no StreamField"


def all_blocks():
    """``{name: block}`` for every previewable block (deduped by name; on a clash the
    site's own block wins over the built-in one)."""
    out = {}
    for (name, builtin), block in sorted(library_blocks().items(), key=lambda kv: kv[0][1]):
        out.setdefault(name, block)
    return out


def library_sections():
    """``[(kind, [(group, [(name, block, label), …]), …]), …]`` for the Block library:
    built-in blocks first, then the site's own — each with its usual groups."""
    found = library_blocks()
    builtin = {n: b for (n, is_b), b in found.items() if is_b}
    site = {n: b for (n, is_b), b in found.items() if not is_b}
    out = []
    if builtin:
        out.append((KIND_BUILTIN, _group(builtin.items())))
    if site:
        out.append((KIND_SITE, _group(site.items())))
    return out


def find_block(name, builtin=None):
    """A previewable block by name, searched across the project (for demo previews).
    ``builtin=True`` picks the built-in block of that name, ``False`` the site's."""
    if builtin is None:
        return all_blocks().get(name)
    return library_blocks().get((name, bool(builtin)))
