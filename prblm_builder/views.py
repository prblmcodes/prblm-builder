"""Admin views for the page builder.

The builder itself is the page editor's "Content" tab (``panels.LayoutBuilderPanel``);
``builder_context`` gives its template what it needs. The views here serve it:

- ``preview``      one section in a canvas frame: stored demo previews (``GET``), the
                   section's current, unsaved form values (``POST``), or the site's
                   header / footer;
- ``new_section``  the Wagtail form state of a section to add: demo content for a block,
                   or a copy of a stored section (paste);
- ``demo``         the Block library.

Pages are saved only through Wagtail's own edit form (Save draft / Publish).
"""
import json
import logging
import re

from django.apps import apps as django_apps
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.html import strip_tags
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_http_methods
from wagtail.models import Page

from . import chrome
from . import previews, registry
from . import settings as cfg

logger = logging.getLogger("prblm_builder")


# ----------------------------------------------------------------- helpers
def _editing_page(page_id):
    """The page as the editor sees it: its latest revision (the draft), like Wagtail's own
    edit view — not the published row, which may be older."""
    page = _specific_page(page_id)
    try:
        return page.get_latest_revision_as_object()
    except Exception:
        return page


def _specific_page(page_id):
    try:
        page_id = int(page_id)
    except (TypeError, ValueError):
        raise Http404("Bad page id.")
    return get_object_or_404(Page, id=page_id).specific


def _can_edit(page, user):
    return page.permissions_for_user(user).can_edit()


def _model(label):
    """The page model for ``"app_label.ModelName"``, or 404."""
    try:
        model = django_apps.get_model(*(label or "").split("."))
    except (ValueError, LookupError, TypeError):
        model = None
    if model is None or not issubclass(model, Page):
        raise Http404("Unknown page model.")
    return model


def _scope(request):
    """``(page, model)`` the request is about: ``?page=<id>`` (the draft; the user must be
    able to edit it) or ``?model=<app.Model>`` (a new page). Either may be ``None``."""
    if request.GET.get("page"):
        page = _editing_page(request.GET["page"])
        if not _can_edit(page, request.user):
            raise PermissionDenied
        return page, type(page)
    if request.GET.get("model"):
        return None, _model(request.GET["model"])
    return None, None


def _model_label(model):
    return f"{model._meta.app_label}.{model.__name__}"


SWATCH_HOOK = "prblm_builder_swatch_colors"


def _swatch_colors(request):
    """Colours for the background swatches of built-in blocks — ``{"light": "#fff", …}``
    from ``prblm_builder_swatch_colors`` hooks (the blocks app answers with the current
    site's Theme). Empty when nothing provides them: swatches then show names only."""
    from wagtail import hooks
    colors = {}
    for fn in hooks.get_hooks(SWATCH_HOOK):
        try:
            colors.update(fn(request) or {})
        except Exception:
            continue
    return colors


def _settings_meta(stream_block, request=None):
    """``{block type: {"names": [...], "swatches": {field: {choice: colour or ""}}}}`` for
    blocks with ⚙ settings (``Meta.builder_settings``): the section panel shows those
    fields together under "Section settings", and background choices as swatches (with
    the Theme's real colours for built-in blocks)."""
    from .mixins import builder_setting_names
    out, theme = {}, None
    for name, block in stream_block.child_blocks.items():
        names = builder_setting_names(block)
        if not names:
            continue
        swatches = {}
        for field, keys in registry.swatch_choices(block).items():
            colors = {}
            if registry.is_builtin(block):
                if theme is None:
                    theme = _swatch_colors(request)
                colors = theme
            swatches[field] = {k: colors.get(k, "") for k in keys}
        out[name] = {"names": names, "swatches": swatches}
    return out


def _usage_site(site):
    """The site whose pages count for usage order — only when the project has several."""
    from . import sites
    return site if site is not None and sites.multi_site() else None


def _palette(stream_block, site=None):
    """The builder sidebar: ``[{kind, key, groups: [{group, key, blocks: [{type, label}]}]}]``
    — kinds (built-in / site) and groups each foldable by their ``key``, ordered by usage
    on ``site``'s pages (``PRBLM_BUILDER_BLOCK_ORDER``)."""
    from django.utils.text import slugify

    from . import demo as demo_mod
    out = []
    for kind, groups in registry.palette_sections(stream_block):
        groups = registry.order_by_usage(groups, lambda n, b: len(demo_mod.usage(n, b, site)))
        kkey = registry.KIND_KEYS[kind]
        out.append({"kind": kind, "key": kkey, "short": registry.KIND_SHORT[kind], "groups": [
            {"group": g, "key": f"{kkey}:{slugify(g)}",
             "blocks": [item for (n, b, lbl) in items for item in _palette_items(n, b, lbl)]}
            for g, items in groups]})
    return out


def _palette_items(name, block, label):
    """One palette entry for a block, or one per design (built-in Header / Footer, 2.2)."""
    base = {"type": name, "label": label, "description": registry.block_description(block),
            "incomplete": _new_section_problem(name, block), "design": ""}
    _field, choices = registry.designs(block)
    if not choices:
        return [base]
    return [{**base, "design": v, "label": registry.design_label(label, lbl),
             "description": registry.design_note(block, v) or base["description"]} for v, lbl in choices]


def _new_section_problem(name, block):
    """Why a new section of ``block`` can't be filled in with valid demo content (e.g. a
    required snippet the site has none of) — shown on its palette card — or ``""``.
    Built-in blocks always can."""
    from . import demo as demo_mod
    if registry.is_builtin(block):
        return ""
    try:
        value = demo_mod.build(block, name)[0]
    except Exception as exc:
        logger.warning("prblm-builder: no demo content for block %r", name, exc_info=True)
        return type(exc).__name__
    return demo_mod.problem(block, value) or ""


def _unedited_ids(page, field_name):
    """Ids of the page's stored sections that still hold their demo content."""
    from . import demo as demo_mod
    if page is None or not field_name:
        return []
    try:
        stream = getattr(page, field_name)
        raw_by_id = {str(d.get("id")): d.get("value") for d in stream.raw_data}
    except Exception:
        return []
    records = demo_mod.seeded_records(raw_by_id)
    out = []
    for child in stream:
        sid = str(child.id)
        if previews.is_unedited(child.block, child.block_type, raw_by_id.get(sid), page.pk, sid,
                                record=records.get(sid)):
            out.append(sid)
    return out


def _render_block(block, value, request, page=None):
    # Mark the request as a preview so blocks that fill themselves with sample data
    # under preview (the common Wagtail convention) show demo content on the canvas.
    request.is_preview = True
    request.is_prblm_preview = True
    ctx = {"request": request, "sample_fill": True}
    if page is not None:
        ctx["page"] = page
    return block.render(value, context=ctx)


def _render_block_safe(block, value, request, page=None):
    try:
        return _render_block(block, value, request, page)
    except Exception as exc:
        from django.utils.html import escape
        logger.warning("prblm-builder: couldn't render a preview of %s", type(block).__name__, exc_info=True)
        detail = str(exc).strip()[:200]
        return (f'<div style="padding:24px;font-family:sans-serif;color:#7a1010;'
                f'background:#fdecec">Preview unavailable: {escape(type(exc).__name__)}'
                f'{": " + escape(detail) if detail else ""}</div>')


_VISIBLE_TAGS = re.compile(r"<(img|picture|svg|video|iframe|canvas|object|embed|hr)\b", re.I)


def _is_blank(html):
    """True if rendered HTML shows nothing: no text and no media."""
    html = str(html or "")
    return not strip_tags(html).strip() and not _VISIBLE_TAGS.search(html)


def _preview_problem(block_name, block, request):
    """Why a block can't be previewed on its own (``None`` if it can): it errors, or
    renders nothing with demo content (e.g. a link/button fragment)."""
    from . import demo
    try:
        value, src_page = demo.build(block, block_name)
        html = _render_block(block, previews.trim_for_demo(block, value), request, src_page)
    except Exception as exc:
        logger.warning("prblm-builder: couldn't preview block %r", block_name, exc_info=True)
        detail = str(exc).strip()[:200]
        return f"Error while rendering ({type(exc).__name__}{': ' + detail if detail else ''})"
    if _is_blank(html):
        return "Shows no text or images with demo content"
    issue = demo.problem(block, value)
    if issue:
        return f"Its demo content doesn't pass the block's validation ({issue})"
    return None


# ----------------------------------------------------------------- page options (sidebar "Page" tab)
PAGE_OPTIONS_HOOK = "prblm_builder_page_options"


def _page_options(request, page=None, model=None):
    """Options shown in the builder sidebar's "Page" tab, from ``prblm_builder_page_options``
    hooks: ``[{name, label, help, value, chrome, manage_url, choices: [{value, label, set}]}]``.
    ``set`` maps edit-form field names to the values that choice writes into them."""
    from wagtail import hooks
    out = []
    for fn in hooks.get_hooks(PAGE_OPTIONS_HOOK):
        try:
            out.extend(fn(request, page, model) or [])
        except Exception:
            logger.warning("prblm-builder: a %s hook failed", PAGE_OPTIONS_HOOK, exc_info=True)
            continue
    # Header / footer that nothing lets the editor choose (the site's own page types):
    # explain where they come from instead of leaving editors looking for an option.
    # A page type that decides its own header/footer in code, or the site's template,
    # replaces any generic note, so the tab never points at a file the canvas doesn't use.
    for kind in ("header", "footer"):
        src = chrome.source(kind, request, page, model)
        current = next((o for o in out if o.get("name") == kind), None)
        if current is not None and (current.get("choices") or src[0] == "default"):
            continue                                   # a real choice (Builder page) / plugin default
        info = _chrome_info(kind, page, request, model, src)
        if current is None:
            out.append(info)
        else:
            out[out.index(current)] = info
    for opt in out:
        for choice in opt.get("choices", []):
            choice["set_json"] = json.dumps(choice.get("set", {}))
    return out


def _chrome_info(kind, page=None, request=None, model=None, src=None):
    """An information-only "Page" tab entry: where this page's header/footer really come
    from (see ``chrome.source``), in words an editor can act on."""
    noun = kind
    src = src or chrome.source(kind, request, page, model)
    dev = ""
    if src[0] == "page" and src[1]:
        # The hook's code decides; it may or may not be the site's shared one (a hook
        # says so with chrome.Shared), so the note doesn't claim either.
        text = (f"This page type sets its {noun} in code, so it isn't edited here. Ask "
                f"your developer where to change it.")
        dev = (f"For developers: a prblm_builder_chrome_for_page hook gives it. If it's "
               f"the site's shared {noun}, return prblm_builder.chrome.Shared(html, "
               f"template=…) and this note says so.")
    elif src[0] == "shared":
        from .sites import site_for
        site = site_for(page, request)
        where = f"other pages of “{site.site_name or site.hostname}”" if site else "other pages"
        text = (f"Your site's shared {noun}, the same as on {where}. Changing it changes "
                f"those pages too, so it isn't edited here.")
        dev = f"For developers: the template {src[1]}." if src[1] else ""
    elif src[0] == "page":
        text = (f"This page type has no separate {noun}. If it needs one, build it from "
                f"sections on the page.")
    elif src[0] == "live":
        text = (f"Your site's {noun}, as on the live page. It's part of the site's page "
                f"template, so it isn't edited here.")
        where = f"the part matching “{src[1]}”" if src[1] else f"the page's own <{kind}>"
        dev = (f"For developers: taken from the rendered page ({where}); "
               f"PRBLM_BUILDER_{kind.upper()}_SELECTOR picks another part.")
    elif src[0] == "template":
        from .sites import site_for
        site = site_for(page, request)
        where = f"every page of “{site.site_name or site.hostname}”" if site else "every page"
        text = (f"Your site's shared {noun}, the same on {where} that shows it. Changing it "
                f"changes all those pages, so it isn't edited here.")
        dev = f"For developers: the template {src[1]}."
    else:
        text = f"No {noun} is shown on the canvas for this page type."
        dev = (f"For developers: set PRBLM_BUILDER_{kind.upper()}_TEMPLATE (or a site's "
               f"“{kind}_template”) to show your site's {noun} here.")
    hint = f"{noun.capitalize()}s can be chosen per page on Builder pages."
    return {"name": kind, "label": noun.capitalize(), "info": text,
            "hint": f"{dev} {hint}".strip()}


# ----------------------------------------------------------------- site header / footer
def _has_chrome(kind, request, page=None, model=None):
    """Whether the header/footer shows anything (an empty template or hook result, e.g.
    ``""`` or an empty StreamField, takes no space on the canvas)."""
    return not _is_blank(chrome.html(kind, request, page, model))


# ----------------------------------------------------------------- the builder tab
def builder_context(request, instance, form=None, field_name=None):
    """What the builder tab's template needs, for ``instance`` (a page being edited, or a
    new unsaved one). The sections themselves come from Wagtail's form, in the browser."""
    from .sites import config as site_config, site_for
    model = type(instance)
    field_name, stream_block = registry.stream_block_for(model, field_name or None)
    if not stream_block:
        return {"builder_ok": False}
    page = None
    if getattr(instance, "pk", None):
        try:
            page = _editing_page(instance.pk)
        except Http404:
            page = None
    if page is not None:
        scope = f"page={page.pk}"
    else:
        scope = f"model={_model_label(model)}"
        match = getattr(request, "resolver_match", None) if request is not None else None
        parent = match.kwargs.get("parent_page_id") if match else None
        if parent:
            scope += f"&parent={int(parent)}"
    site = site_for(page, request)
    palette = _palette(stream_block, _usage_site(site))
    preview_url = reverse("prblm_builder:preview")
    page_options = _page_options(request, page=page, model=None if page else model)
    kwargs = {"page": page} if page is not None else {"model": model}
    labels = {n: registry.block_label(n, b) for n, b in stream_block.child_blocks.items()}
    return {
        "builder_ok": True,
        "field_name": field_name,
        "palette": palette,
        "show_kinds": len(palette) > 1,
        "builder_config": {
            "field": field_name,
            "scope": scope,
            "preview": preview_url,
            "newSection": reverse("prblm_builder:new_section"),
            "pageId": page.pk if page is not None else None,
            "labels": labels,
            "unedited": _unedited_ids(page, field_name),
            "settings": _settings_meta(stream_block, request),
            "canvasWidth": cfg.canvas_width(),
            "canvasHeight": cfg.canvas_height(),
            "canvasOverlap": bool(site_config(site=site)["canvas_overlap"]),
            # The page's own content around the sections (PREVIEW_FROM_PAGE, 2.2).
            "around": (f"{reverse('prblm_builder:page_around')}?{scope}"
                       if _around_on(request, page, model) else ""),
        },
        "shell_error": _shell_error(request, page, None if page else model),
        "page_options": page_options,
        "page_options_editable": any(o.get("choices") for o in page_options),
        "preview_url": preview_url,
        "context_param": scope,
        "chrome_base": f"{preview_url}?{scope}",
        "header_src": f"{preview_url}?{scope}&chrome=header" if _has_chrome("header", request, **kwargs) else "",
        "footer_src": f"{preview_url}?{scope}&chrome=footer" if _has_chrome("footer", request, **kwargs) else "",
        "demo_url": reverse("prblm_builder:demo") if cfg.demo_enabled() else "",
        "admin_tweaks": cfg.admin_tweaks(),
        # A save that came back with errors: keep what the builder knew about new sections.
        "restore_seeded": form.data.get("_pb_seeded", "") if getattr(form, "is_bound", False) else "",
        "restore_copies": form.data.get("_pb_copies", "") if getattr(form, "is_bound", False) else "",
    }


def _around_on(request, page=None, model=None):
    """Whether the canvas shows the page's own content around the sections: previews come
    from the real page, and it could be rendered."""
    shell = _shell(request, page, None if page else model)
    return shell is not None and shell.ok


def _shell_error(request, page=None, model=None):
    """Why previews couldn't be made from the real page (``""`` when they could, or the
    mode is off) — shown above the sections in the sidebar."""
    shell = _shell(request, page, model)
    return shell.error if shell is not None and not shell.ok else ""


def builder(request, page_id):
    """The builder is the page editor's Content tab: this old address opens the editor."""
    page = _specific_page(page_id)
    if not _can_edit(page, request.user):
        raise PermissionDenied
    return redirect("wagtailadmin_pages:edit", page.pk)


def builder_new(request):
    """Old address of the new-page builder: pages are created from the page explorer."""
    return redirect("wagtailadmin_explore_root")


# ----------------------------------------------------------------- new sections
def new_section(request):
    """The Wagtail form state for a section to add, as JSON:
    ``{"type", "label", "state", "seeded"}``.

    - ``?page=<id>`` or ``?model=<app.Model>`` with ``&block=<name>``: demo content for a
      new section (``seeded`` holds its hashes, sent back with the save);
    - with ``&source_page=<id>&source=<section id>`` instead of ``block``: a copy of that
      stored section (Paste); ``seeded`` is set when it still holds its demo content.
    """
    from . import demo as demo_mod
    page, model = _scope(request)
    if model is None:
        raise Http404("No page or model given.")
    _field, stream_block = registry.stream_block_for(model)
    if not stream_block:
        raise Http404("This page type has no builder-enabled StreamField.")
    if request.GET.get("source"):
        src_page = _editing_page(request.GET.get("source_page") or 0)
        if not _can_edit(src_page, request.user):
            raise PermissionDenied
        src_field, _sb = registry.stream_block_for(type(src_page))
        child = next((c for c in (getattr(src_page, src_field) if src_field else [])
                      if str(c.id) == request.GET["source"]), None)
        if child is None or child.block_type not in stream_block.child_blocks:
            raise Http404("That section isn't there any more.")
        name, value = child.block_type, child.value
        block = stream_block.child_blocks[name]
        record = demo_mod.seeded_record(child.id)
        seeded = None
        if record and demo_mod.content_hash(block, block.get_prep_value(value)) == record[0]:
            seeded = {"hash": record[0], "fields": record[1]}
    else:
        name = request.GET.get("block") or ""
        block = stream_block.child_blocks.get(name)
        if block is None:
            raise Http404(f"Unknown block {name!r}")
        value = registry.with_design(block, demo_mod.build(block, name)[0], request.GET.get("design"))
        seeded = demo_mod.seeded_info(block, block.get_prep_value(value))
    return JsonResponse({"type": name, "label": registry.block_label(name, block),
                         "state": block.get_form_state(value), "seeded": seeded})


def _theme_class(request):
    """Wagtail's theme classes for the user (light / dark / system, contrast), like the
    admin's own <html> — for the Block library, which isn't an admin page. Wagtail's
    `admin_theme_classname` tag isn't used: on 7.0 it needs a request in the context."""
    theme, contrast = "system", "system"
    try:
        profile = request.user.wagtail_userprofile
        theme = profile.theme or theme
        contrast = (profile.contrast or contrast).split("_")[0]
    except Exception:          # no profile yet, anonymous user, an older/newer Wagtail
        pass
    return f"w-theme-{theme} w-contrast-{contrast}"


def _library_preview_notes(request, models, site=None):
    from django.utils.text import capfirst
    """Notes about how the library's previews are made: ``(shell_errors, drift)``.
    ``shell_errors``: ``[{"label", "error"}]`` page types whose real page couldn't be
    rendered (``PRBLM_BUILDER_PREVIEW_FROM_PAGE``; their cards use the preview settings).
    ``drift``: without that mode (and without a preview template), the stylesheets a real
    page has that previews don't load, and the other way round — or ``None``."""
    from . import pageshell
    from .sites import config
    conf = config(request=request, site=site)
    errors, drift = [], None
    try:
        if conf.get("from_page"):
            for model in models:
                shell = pageshell.get(request, model=model, site=site)
                if shell is not None and not shell.ok:
                    errors.append({"label": capfirst(str(model._meta.verbose_name)), "error": shell.error})
        elif not conf.get("template"):
            # Built-in Builder pages are self-contained: compare with the site's own types.
            site_models = [m for m in models if not m.__module__.startswith(registry.BUILTIN_MODULE)]
            found = pageshell.stylesheet_drift(request, site_models, conf)
            if found:
                page, missing, extra = found
                drift = {"page": page.title, "missing": missing, "extra": extra}
    except Exception:
        logger.warning("prblm-builder: couldn't check the previews against a real page", exc_info=True)
    return errors, drift


def _library_model(entry, pages):
    """``(model, name)``: the page type a Block library card previews its block on — the
    one with the most published pages using it (ties: the first found)."""
    counts = {}
    for p in pages:
        counts[type(p)] = counts.get(type(p), 0) + 1
    best = max(entry["models"], key=lambda mn: counts.get(mn[0], 0))
    return best


def demo(request):
    """The block library — every previewable block in the project, grouped, each with
    a live demo preview (same content engine as the builder). Admin-only via the URL."""
    if not cfg.demo_enabled():
        raise Http404("The block library is disabled (PRBLM_BUILDER_DEMO).")
    from django.utils.text import capfirst, slugify

    from . import demo as demo_mod
    from . import sites
    groups, unpreviewable, kinds = [], [], []
    entries = registry.library_entries()
    scope_all = cfg.library_scope() == "all"
    # Several sites: the switcher picks whose CSS previews use AND whose pages count in
    # "Used on N pages" ("all" = every site, default preview styles).
    site_choices = sites.choices()
    site_host, usage_site = "", None
    if site_choices:
        wanted = request.GET.get("site")
        known = [h for h, _l in site_choices]
        current = sites.site_for(request=request)
        site_host = wanted if wanted in known else (current.hostname if current and current.hostname in known else known[0])
        if site_host != sites.ALL:
            from wagtail.models import Site
            usage_site = Site.objects.filter(hostname=site_host).first()
    site_param = f"&site={site_host}" if site_host and site_host != sites.ALL else ""
    page_types, card_models = {}, []
    by_kind = {registry.KIND_BUILTIN: [], registry.KIND_SITE: []}
    for e in entries:
        by_kind[registry.KIND_BUILTIN if e["builtin"] else registry.KIND_SITE].append(e)
    for kind in (registry.KIND_BUILTIN, registry.KIND_SITE):
        kind_entries = by_kind[kind]
        if not kind_entries:
            continue
        lookup = {id(e["block"]): e for e in kind_entries}
        kind_groups = registry._group((e["name"], e["block"]) for e in kind_entries)
        kind_groups = registry.order_by_usage(
            kind_groups, lambda n, b: len(demo_mod.usage(n, b, usage_site)))
        kkey = registry.KIND_KEYS[kind]
        kind_entry = {"kind": kind, "key": kkey, "short": registry.KIND_SHORT[kind], "groups": []}
        for g, items in kind_groups:
            ok = []
            for name, block, label in items:
                e = lookup[id(block)]
                if e["clash"]:
                    label = f"{label} ({type(block).__name__})"
                problem = _preview_problem(name, block, request)
                if problem:
                    unpreviewable.append({"name": name, "label": label, "reason": problem})
                    continue
                pages = demo_mod.usage(name, block, usage_site)
                src_kind, src_page = demo_mod.source(block, name)
                model, model_name = _library_model(e, pages)
                if model not in card_models:
                    card_models.append(model)
                for m, _n in e["models"]:
                    page_types[registry.model_label(m)] = str(m._meta.verbose_name)
                field = registry.target_field_name(model) if not scope_all else None
                if field is None:
                    field = next((f.name for f in registry._streamfields(model)
                                  if model_name in f.stream_block.child_blocks), "")
                ok.append({"name": name, "label": label, "builtin": e["builtin"],
                           "id": registry.entry_id(e),
                           "description": registry.block_description(block),
                           "origin": e["origin"] if scope_all else "",
                           "source": src_kind,
                           "source_page": {"title": src_page.title,
                                           "url": reverse("wagtailadmin_pages:edit", args=[src_page.pk])}
                           if src_page is not None else None,
                           "used": len(pages),
                           "pages": [{"title": p.title,
                                      "url": reverse("wagtailadmin_pages:edit", args=[p.pk])}
                                     for p in pages[:12]],
                           "added_on": [capfirst(str(m._meta.verbose_name)) for m, _n in e["models"]],
                           "models": " ".join(registry.model_label(m) for m, _n in e["models"]),
                           "src": (f"?model={registry.model_label(model)}&field={field}"
                                   f"&block={model_name}&demo=1&trim=1{site_param}")})
                _field, choices = registry.designs(block)
                if choices:
                    # One card per design (built-in Header / Footer, 2.2); "Used on" counts
                    # pages using the block in any design.
                    card = ok.pop()
                    for v, lbl in choices:
                        ok.append({**card, "label": registry.design_label(card["label"], lbl),
                                   "description": registry.design_note(block, v) or card["description"],
                                   "id": f"{card['id']}--{v}", "any_design": True,
                                   "src": f"{card['src']}&design={v}"})
            if ok:
                entry = {"kind": kind, "group": g, "key": f"{kkey}:{slugify(g)}", "blocks": ok}
                groups.append(entry)
                kind_entry["groups"].append(entry)
        if kind_entry["groups"]:
            kinds.append(kind_entry)
    sections = [k for k in by_kind if by_kind[k]]
    shell_errors, drift = _library_preview_notes(request, card_models, usage_site)
    return render(request, "prblm_builder/demo.html", {
        "theme_class": _theme_class(request),
        "groups": groups,
        "kinds": kinds,
        # Kind headings ("Built-in blocks" / "Your site's blocks") only when both exist.
        "show_kinds": len(sections) > 1,
        "total": sum(len(g["blocks"]) for g in groups),
        "unpreviewable": unpreviewable,
        "preview_url": reverse("prblm_builder:preview"),
        "site_choices": sites.library_choices() if site_choices else [],
        # Tabs for a few sites (+ "All sites"); a dropdown beyond that.
        "site_tabs": len(site_choices) - 1 <= sites.SITE_TABS_MAX,
        "admin_home": reverse("wagtailadmin_home"),
        "site": site_host,
        "site_param": site_param,
        "shell_errors": shell_errors,
        "drift": drift,
        "page_types": sorted(page_types.items(), key=lambda kv: kv[1].lower()),
        "without_builder": [{"label": str(m._meta.verbose_name), "model": registry.model_label(m),
                             "reason": reason} for m, reason in registry.pages_without_builder()],
        "site_label": dict(site_choices).get(site_host, "") if site_choices else "",
        "site_scoped": usage_site is not None,
        "canvas_height": cfg.canvas_height(),
        "canvas_width": cfg.canvas_width(),
        "menu_label": cfg.menu_label(),
    })


# ----------------------------------------------------------------- block preview (iframe body)
def _shell(request, page=None, model=None):
    """The site's real page to put previews in (``PRBLM_BUILDER_PREVIEW_FROM_PAGE``), or
    ``None`` (mode off). A page that can't be rendered gives a ``Shell`` with ``error``
    set; previews then use the preview settings."""
    from . import pageshell
    try:
        return pageshell.get(request, page, model)
    except Exception:
        logger.warning("prblm-builder: couldn't prepare real-page previews", exc_info=True)
        return None


def _preview_field(model, request):
    """``(field_name, stream_block)`` a preview is about: the model's builder field, or a
    StreamField named by ``?field=`` (the Block library, which also lists page types and
    fields without the builder with ``PRBLM_BUILDER_LIBRARY_SCOPE = "all"``)."""
    from wagtail.fields import StreamField
    wanted = request.GET.get("field")
    if wanted:
        try:
            field = model._meta.get_field(wanted)
        except Exception:
            raise Http404("Unknown field.")
        if not isinstance(field, StreamField):
            raise Http404("Not a StreamField.")
        return wanted, field.stream_block
    return registry.stream_block_for(model)


# ----------------------------------------------------------------- block preview (iframe body)
@xframe_options_sameorigin  # admin responses default to X-Frame-Options: DENY; the
@require_http_methods(["GET", "POST"])  # builder frames this from the same origin.
def preview(request):
    """Render one block for a canvas / Block library frame.

    ``GET  ?page=<id>|model=<app.Model>&block=<name>`` → demo content of that block
    (``&trim=1`` shortens long text, for thumbnails; ``&field=<name>`` picks another of the
    model's StreamFields — the Block library names model, field and block, so blocks
    that share a name on different page types are told apart); without page/model the block is
    found anywhere in the project (Block library, ``&builtin=1`` for the built-in one).
    ``POST ?page=<id>|model=<app.Model>`` with one section's form fields (renumbered as
    the field's only section, ``<field>-count=1``) → that section as it is in the editor
    right now, unsaved.
    ``GET  ?…&chrome=header|footer`` → the site's header / footer around the page;
    ``&site_template=<path>`` → that one of the site's registered header / footer templates
    (2.2: the Header / Footer gallery; any other path → 404).
    """
    # Lets the site's template tags (analytics, tracking, SEO) skip themselves in previews.
    request.is_prblm_preview = True
    page, model = _scope(request)
    shell = _shell(request, page, model)
    chrome_kind = request.GET.get("chrome")
    if chrome_kind in ("header", "footer"):
        request.is_preview = True
        wanted = request.GET.get("site_template")
        if wanted:
            if not chrome.is_registered(chrome_kind, wanted, page, request):
                raise Http404("Not a registered header / footer template.")
            html = chrome.template_html(chrome_kind, request, page, path=wanted)
        else:
            html = chrome.html(chrome_kind, request, page, None if page else model)
        # Nothing to show → an empty frame (the canvas hides it), not an error page.
        return HttpResponse(previews.frame("" if _is_blank(html) else html, request, page=page,
                                           shell=shell))

    field_name, stream_block = _preview_field(model, request) if model else (None, None)
    if request.method == "POST":
        if stream_block is None:
            raise Http404("No page or model given.")
        try:
            value = stream_block.value_from_datadict(request.POST, request.FILES, field_name)
            child = next(iter(value), None)
        except Exception:
            logger.warning("prblm-builder: couldn't read a section from the form", exc_info=True)
            child = None
        if child is None:
            return HttpResponse(previews.frame("", request, page=page, shell=shell))
        html = _render_block_safe(child.block, child.value, request, page)
        return HttpResponse(previews.frame(html, request, page=page, shell=shell,
                                           block_type=child.block_type))

    block_name = request.GET.get("block")
    # Scoped to a page/model → that field's block; otherwise (demo) resolve anywhere.
    block = stream_block.child_blocks.get(block_name) if stream_block is not None \
        else registry.find_block(block_name, builtin=True if request.GET.get("builtin") == "1" else None)
    if block is None:
        raise Http404(f"Unknown block {block_name!r}")
    # Demo content: prefer a real instance of this block used on the site — real images
    # and copy, and its page as context so hero-style blocks (which read the page's
    # title / header_image / excerpt) render fully instead of an empty band.
    from . import demo as demo_mod
    value, src_page = demo_mod.build(block, block_name)
    value = registry.with_design(block, value, request.GET.get("design"))
    if request.GET.get("trim") == "1":
        value = previews.trim_for_demo(block, value)
    html = _render_block_safe(block, value, request, src_page or page)
    return HttpResponse(previews.frame(html, request, page=page, shell=shell,
                                       block_type=block_name if model else None))


# ----------------------------------------------------------------- the page canvas (2.1)
def page_canvas_context(request, instance, parts):
    """What the page canvas tab's template needs (``panels.PageCanvasPanel``)."""
    model = type(instance)
    if getattr(instance, "pk", None):
        scope = f"page={instance.pk}"
    else:
        scope = f"model={_model_label(model)}"
        match = getattr(request, "resolver_match", None) if request is not None else None
        parent = match.kwargs.get("parent_page_id") if match else None
        if parent:
            scope += f"&parent={int(parent)}"
    return {
        "canvas_config": {
            "render": f"{reverse('prblm_builder:page_canvas')}?{scope}",
            "canvasWidth": cfg.canvas_width(),
            "parts": {p["id"]: p["label"] for p in parts},
        },
        "demo_url": reverse("prblm_builder:demo") if cfg.demo_enabled() else "",
        "admin_tweaks": cfg.admin_tweaks(),
    }


def _canvas_object(request):
    """``(page, parent)`` for the page canvas: the page being edited (its draft) or a new
    one under ``parent`` — with the user's permission checked, as Wagtail's preview does."""
    if request.GET.get("page"):
        page = _editing_page(request.GET["page"])
        if not _can_edit(page, request.user):
            raise PermissionDenied
        parent = page.get_parent()
        return page, parent.specific if parent is not None else None
    model = _model(request.GET.get("model"))
    try:
        parent = _specific_page(request.GET.get("parent"))
    except Http404:
        raise Http404("A new page needs ?parent=<id>.")
    if not parent.permissions_for_user(request.user).can_add_subpage():
        raise PermissionDenied
    page = model()
    # A realistic tree position, as Wagtail's own preview of a new page does.
    page.depth = parent.depth + 1
    if parent.is_leaf():
        page.path = page._get_path(parent.path, page.depth, 1)
    else:
        page.path = parent.get_last_child()._inc_path()
    return page, parent


@require_http_methods(["POST"])
def page_canvas(request):
    """The whole page for the page canvas, rendered from the editor's unsaved form (POSTed
    as is) the way Wagtail's preview panel renders it, with the places that show a field
    marked (``pagecanvas.markup``). JSON: ``{"ok": true, "html"}``; ``{"ok": false,
    "invalid": true, "error"}`` while a field's value can't be used; ``{"ok": false,
    "error"}`` when the page can't be rendered."""
    import uuid

    from . import pagecanvas, pageshell
    from .sites import config as site_config, site_for
    page, parent = _canvas_object(request)
    panel = _canvas_panel(type(page))
    if panel is None:
        raise Http404("This page type has no page canvas.")
    data = request.POST.copy()
    if not data.get("title"):
        data["title"] = "Placeholder title"
    if not data.get("slug"):
        data["slug"] = str(uuid.uuid4())
    form_class = type(page).get_edit_handler().get_form_class()
    form = form_class(data, instance=page, parent_page=parent, for_user=request.user)
    if hasattr(form, "defer_required_fields"):
        form.defer_required_fields()
    if not form.is_valid():
        return JsonResponse({"ok": False, "invalid": True, "error": _form_problem(form)})
    try:
        form.save(commit=False)
        if not page.pk and parent is not None:
            page.set_url_path(parent)
        html = pageshell._render(page, request, None, None, extra={"prblm_canvas": True})
        conf = site_config(site=site_for(page if page.pk else parent, request))
        html = pagecanvas.markup(html, page, panel.parts, request,
                                 conf.get("header_selector"), conf.get("footer_selector"))
    except Exception as e:
        logger.warning("prblm-builder: couldn't render %s for the page canvas", type(page).__name__,
                       exc_info=True)
        return JsonResponse({"ok": False, "error": f"{type(e).__name__}: {e}"[:400]})
    return JsonResponse({"ok": True, "html": html})


@require_http_methods(["POST"])
def page_around(request):
    """The page's own content before and after its sections (a title and an intro the
    template renders above the StreamField…; 2.2), for the builder's canvas with
    ``PRBLM_BUILDER_PREVIEW_FROM_PAGE``: rendered from the editor's unsaved form (POSTed as
    is), so it follows the Page tab while you type. Read-only on the canvas. JSON:
    ``{"ok": true, "above", "below"}`` (each a whole preview page, or ``""``);
    ``{"ok": false, "invalid": true, "error"}`` while a field's value can't be used;
    ``{"ok": false, "error"}`` when the page can't be rendered."""
    import uuid

    from . import pageshell
    from .sites import config as site_config, site_for
    request.is_prblm_preview = True
    page, parent = _canvas_object(request)
    field_name, stream_block = registry.stream_block_for(type(page))
    if stream_block is None:
        raise Http404("This page type has no builder.")
    conf = site_config(page if page.pk else None, request, site_for(page if page.pk else parent, request))
    if not conf.get("from_page"):
        raise Http404("Previews from the real page are off.")
    data = request.POST.copy()
    # The sections aren't needed (the render puts a placeholder in their place), so a
    # section with a value that can't be used yet doesn't stop the title from updating.
    for key in [k for k in data if k.startswith(field_name + "-")]:
        del data[key]
    data[f"{field_name}-count"] = "0"
    title = data.get("title", "")
    if not title:
        data["title"] = "Placeholder title"
    if not data.get("slug"):
        data["slug"] = str(uuid.uuid4())
    form_class = type(page).get_edit_handler().get_form_class()
    form = form_class(data, instance=page, parent_page=parent, for_user=request.user)
    if hasattr(form, "defer_required_fields"):
        form.defer_required_fields()
    if field_name in form.fields:
        form.fields[field_name].required = False
    if not form.is_valid():
        return JsonResponse({"ok": False, "invalid": True, "error": _form_problem(form)})
    try:
        form.save(commit=False)
        page.title = title               # a new page's empty title stays empty on the canvas
        if not page.pk and parent is not None:
            page.set_url_path(parent)
        html = pageshell._render(page, request, field_name, stream_block)
        shell = pageshell.parse(html, conf.get("header_selector"), conf.get("footer_selector"), page)
    except Exception as e:
        logger.warning("prblm-builder: couldn't render %s for the content around its sections",
                       type(page).__name__, exc_info=True)
        return JsonResponse({"ok": False, "error": f"{type(e).__name__}: {e}"[:400]})
    return JsonResponse({
        "ok": True,
        "above": previews.shell_frame(shell.above, shell) if shell.above else "",
        "below": previews.shell_frame(shell.below, shell) if shell.below else "",
    })


def _canvas_panel(model):
    from .panels import PageCanvasPanel
    from .integration import _walk
    try:
        handler = model.get_edit_handler()
    except Exception:
        return None
    return next((p for p in _walk(handler) if isinstance(p, PageCanvasPanel)), None)


def _form_problem(form):
    """The first problem of an invalid editor form, in words."""
    for name, errors in form.errors.items():
        label = form.fields[name].label if name in form.fields else ""
        return f"{label or name}: {errors[0]}" if name != "__all__" else str(errors[0])
    for formset in getattr(form, "formsets", {}).values():
        for errors in getattr(formset, "errors", []) or []:
            for name, errs in (errors or {}).items():
                return f"{name}: {errs[0]}"
    return "A field has a value that can't be used yet."
