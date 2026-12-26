# prblm-builder — development history & design notes

This document is the curated record of how **prblm-builder** was built, the decisions
behind it, the bugs that shaped it, and what's left to do. It was written so that anyone
(human or an AI assistant in a fresh session) can get fully up to speed without the
original chat transcript.

The plugin was developed *inside* a real Wagtail site ("bemore") as a local editable
package under `packages/prblm-builder/`, then extracted to this standalone repo. Nothing
in this doc depends on that host site; it works on any Wagtail project.

---

## 1. What it is

A visual **drag-and-drop page builder** for Wagtail. It turns the page editor's
**Content** tab into a canvas where you compose a page by dragging the site's *own*
StreamField blocks — reorder, duplicate, delete, with live desktop-scaled previews — and
edit a section's words and images in a dialog over the page while the canvas updates as
you type.
Everything saves with the page's own **Save draft / Publish** (nothing extra to save).
(Until 2.0 the builder was a separate **Layout** tab next to Content; see the journey.)

Design pillars:

- **No block list to maintain.** It discovers blocks by introspecting each page model's
  StreamField(s).
- **Zero per-model wiring.** It puts the builder in the editor of every block-based page
  model automatically, from the app's `ready()`.
- **Wagtail's own form.** (2.0) The canvas drives Wagtail's StreamField editor and the page
  saves exactly as Wagtail saves it — no second copy of the sections to reconcile. (1.x
  wrote the arrangement into hidden fields and reconciled it on save.)
- **Realistic previews.** Demo content prefers a *real* instance of each block used
  elsewhere on the site (real images + copy), falling back to deterministic synthesis.

---

## 2. Architecture

### Block discovery — `registry.py`
Pure introspection, no site-specific code.
- `target_field_name(model)` — the StreamField to build on a model: the first configured
  name (`PRBLM_BUILDER_FIELD_NAMES`, default `["body"]`) the model actually has.
- `enabled_page_models()` — every `Page` subclass with a target StreamField (or the
  explicit `PRBLM_BUILDER_PAGE_MODELS` list).
- `stream_block_for(model)` → `(field_name, stream_block)`.
- `grouped_blocks(stream_block)` — palette groups for one field.
- `all_blocks()` / `library_sections()` / `find_block(name)` — the Block library's
  catalogue. Scope is `PRBLM_BUILDER_LIBRARY_SCOPE`: `"builder"` (default, since 0.2) =
  the top-level blocks of the builder-enabled page fields, i.e. exactly the palette;
  `"all"` = top-level blocks of every StreamField in the project.
- `hidden(name, block)` — the project asked to keep a block out: its own
  `Meta: builder = False`, or `PRBLM_BUILDER_EXCLUDE_BLOCKS` (name, or dotted class path
  matched with `isinstance`; a path that doesn't import is ignored).
- `previewable(name, block)` — has its own template, isn't `hidden`, and isn't under
  `PRBLM_BUILDER_EXCLUDE_TEMPLATE_PREFIXES` (e.g. email-only blocks). Applies to both the
  palette and the library.

### The editor — `integration.py` + `panels.py` + `layout_panel.html` (2.0)
- `integration.autoenable()` (run from `apps.PrblmBuilderConfig.ready()`) calls
  `enable_model` for every enabled model: it finds the tab holding the target StreamField
  (else the first tab), wraps that tab's panels in `LayoutBuilderPanel(children)` and makes
  it the first tab, keeping its heading (normally "Content"). A 1.x "Layout" tab (an empty
  `LayoutBuilderPanel`) is dropped and its other panels kept with the builder;
  `builder_layout_panels` (the Builder page's header/footer fields) go there too, hidden.
  A handler that already has a `LayoutBuilderPanel` with children (set up by hand) is left
  alone; one the plugin made for a parent page type isn't inherited (`_prblm_made_for` /
  `_prblm_base`). `LayoutBuilderForm` is composed onto the model's `base_form_class`.
  Defensive: a failure for a model is logged and that model just has no builder.
- `LayoutBuilderPanel(PanelGroup)` puts the StreamField's `FieldPanel` first (adding one if
  the tab didn't have it). Its template renders the builder **in the editor page itself**
  (no iframe since 2.0): the StreamField panel inside the section dialog (`#pb-edit`, a
  fixed overlay — z-index 300: above Wagtail's header and action bar, below its choosers
  at 490+; not `<dialog>.showModal()`, whose top layer would hide and make inert Wagtail's
  own pop-ups), the other panels in the sidebar's **Page** tab, and `pb-config` JSON
  from `views.builder_context`.
- `stream-hook.js` loads before the StreamField is built and wraps telepath's
  `wagtail.blocks.StreamBlock` `render` to keep each StreamBlock object by prefix
  (`window.__prblmStreams`) — Wagtail 7.0 has no `#<field>-root.rootBlock`, 8.1 has both.
  The StreamBlock API used (`insert`, `moveBlock`, `deleteBlock`, `children[i]` with
  `getState()` / `getDuplicatedState()` / `block.setState()`) is the same in 7.0 and 8.1.
  If neither is found within 10s, the builder shows `.pb-alert` and Wagtail's own
  StreamField editor (`pb-native`).

### Saving — Wagtail's own form + `forms.py` (2.0)
- `builder.js` mirrors `stream.children` on the canvas (by id) and every change goes
  through Wagtail's StreamField JS: add = `insert({type, value: state, id})` with the form
  state from `views.new_section` (`block.get_form_state(demo value)`), move = `moveBlock`,
  delete = `deleteBlock`, duplicate = `getDuplicatedState()`, paste = the copied state (or,
  after a reload, `new_section?source_page&source` from the saved draft). Each change
  dispatches `change` on the form, so Wagtail's auto-save (8.1) and unsaved-changes warning
  see it. Save draft / Publish then save the StreamField exactly as Wagtail does.
- The section dialog shows Wagtail's StreamField form **one section at a time**: CSS hides
  the other top-level children, inserters and headers (`pb-top-child` / `pb-active`);
  `Meta.builder_settings` field wrappers move to the dialog's **Settings** tab (background
  swatches) while open and back on close. It closes with Done / ✕ / Esc (unless one of
  Wagtail's pop-ups is open) / a click on the backdrop; the canvas then scrolls to the
  section and flashes it (`pb-flash`). Fields are two per row for every block at every
  level (`form-columns.css`, `.pb-edit` rules; the 720px one-column rule skips the
  dialog). A refused save re-renders Wagtail's form with errors; `builder.js` opens the
  first section holding one (on the tab with the error, scrolled to it), else the Page tab.
- What only the builder knows rides along in two hidden inputs: `_pb_seeded`
  (`{id: {hash, fields}}`, new demo sections) and `_pb_copies` (`{new id: source id}`).
  `LayoutBuilderForm.save()` records them as `SeededSection`s — a copy only while its
  content still equals its source's recorded hash. A refused save sends them back
  (`restore_seeded` / `restore_copies`).
- Undo/redo: layout steps are snapshots of `[{id, type, value}]` restored with
  `deleteBlock` / `insert` / `moveBlock` (ids kept); field steps are a section's
  `block.getState()` before/after, one per field (a field change or ~1s pause ends a step).
- 1.x (for the record): `_pb_layout` / `_pb_initial` hidden fields + `layout.reconcile()`
  on save, and a "Save draft now" banner + placeholder title on new pages. Removed in 2.0
  with the outer iframe, tab sync and auto-save waiting.

### Previews — `views.py` (`preview`) + `previews.py` + `builder.js`
- `preview` renders a single block into an iframe document. Modes: **POST**
  `?page=<id>|model=<label>` with one section's current form fields (renumbered as the
  field's only child, `<field>-count=1`) = that section as it is in the editor, unsaved —
  the canvas shows it with `srcdoc`, so moving a section in the DOM never reloads it (2.0);
  GET `?page=<id>&block=<name>` or `?block=<name>` (unscoped) = demo content (`&trim=1` for
  thumbnails); `?chrome=header|footer` = the site header/footer, rendered with
  `page`/`self` when a `?page=` is given. Any `?page=` requires edit permission on that page; malformed
  `?page=` / `?model=` return 404.
- It's decorated `@xframe_options_sameorigin` because admin responses default to
  `X-Frame-Options: DENY`, which would blank the iframes.
- `previews.frame(html, request, page=None, site=None)` wraps the block HTML in a page:
  either the site's own **preview template** (`PRBLM_BUILDER_PREVIEW_TEMPLATE` / the site's
  `template`, section inserted as `{{ prblm_section }}` between
  `<template data-prblm-start/end>` markers) or a minimal shell with the configured CSS / JS
  (`css_tags` / `js_tags`: strings or dicts with `defer`, `type`, `integrity`, inline code,
  import maps) and body class. The shell forces `html,body{height:auto}`. It **strips
  `loading="lazy"`** (lazy images never enter a scaled/offscreen frame). Static paths are
  root-relative (`/static/…`): Wagtail's own preview uses a fake request with the Site's
  host. Which CSS / template applies comes from `sites.config(page, request, site)`
  (global settings, overridden per Wagtail Site by `PRBLM_BUILDER_PREVIEW_SITES`).
- `frames.js` (`prblmFrames.measure(doc, chrome)`) measures the visible, in-flow elements
  of a frame (or those between the markers), margins included; skips `link`/`style`/
  `script`, hidden and absolutely positioned elements; counts a **fixed** element only for
  a header/footer at the top of the frame; looks inside zero-size wrappers. Returns
  `{top, height, mt, mb, collapse}`: `mt` / `mb` are the section's outer margins as the
  page sees them (`edgeMargin` follows first / last children whose margins collapse
  through the section's edge), `collapse` whether its container lets them merge (not a
  flex / grid wrapper). `builder.js` `applyGaps()` overlaps each host (header → sections →
  footer) with the previous by `min(prev.mb, mt)` × scale (0.8). Since 0.9 margins merge the
  CSS way (`edgeMargins`: largest positive + most negative), and `measure` also returns
  `above` / `below` (how far in-flow content — negative margins, nested "pokes" found by
  `pokes()`, skipping absolute/fixed and overflow-clipped things — reaches over the previous /
  next section), `rawTop` (content above the document's top; `measureFrame` pads `<html>` so
  it's never cut off) and, for headers, `overlay` (a fixed/absolute header with no
  background of its own or of a full-width bar inside it). With
  `PRBLM_BUILDER_CANVAS_OVERLAP` (per site: `canvas_overlap`), `applyGaps` pulls a host up by
  `prev.below + this.above` (a transparent header: by its whole height, over the first
  section), and `setClear` makes the frame see-through (its `html,body` background moves to
  the host as a gradient that is transparent over the overlapping strips); a host reaching
  down gets `z-index:2` (`pb-pokes-down`), below the toolbars (3). Every preview `<html>` has
  `prblm-canvas` (shell: attribute; template mode: an inline script at the start of
  `prblm_section`), plus the reduce-motion `<style>` when `PRBLM_BUILDER_REDUCE_MOTION`.
- `builder.js` renders each frame at a **desktop width** (`PRBLM_BUILDER_CANVAS_WIDTH`) and a
  viewport at least `PRBLM_BUILDER_CANVAS_HEIGHT` tall (so `vh` resolves like a real screen),
  scales it to the column (`fitFrame`), shifts it by `top` and sets the host's height to the
  measured part. It re-fits until stable, and on size changes, image loads, web fonts and
  DOM mutations (throttled). An empty header/footer frame collapses (`pb-chrome-empty`).
  The Block library uses the same measuring.

### Previews from the real page — `pageshell.py` (2.1)
- Opt-in `PRBLM_BUILDER_PREVIEW_FROM_PAGE` (per site `from_page`). `pageshell.get(request,
  page, model)` → a `Shell` or `None` (mode off). Which page: the page being edited (its
  draft); for a new page / a Block library card the newest published page of the type
  (`page_for`), else an empty unsaved one.
- `_render`: a shallow **copy** of the page gets a StreamValue with one child per block type
  (default values); each child block's `render` is replaced *on the instance* for the
  duration (under `_LOCK`, and gated by a `ContextVar`, so other threads rendering the same
  block instances meanwhile are unaffected) by one that returns
  `<template data-prblm-slot="name">`; then `page.make_preview_request(...)` (Wagtail's own
  preview path, middleware included). The page's own exception is caught via
  `got_request_exception` (else Wagtail's handler only gives "HTTP 500").
- `parse` (BeautifulSoup — Wagtail depends on it; `select` via soupsieve): head links /
  styles / scripts (no canonical / alternate / admin scripts), html/body attrs, per slot
  the chain of ancestors up to `<body>` as opening/closing tags (so the wrapper can differ
  per block type), header/footer by selector or guess (first `<header>` / last `<footer>`
  not inside main / article / section / aside / nav), body scripts + `<svg>` sprites
  outside header/footer; `<wagtail-userbar>` dropped.
- `previews.shell_frame` builds the frame from it (section between the start/end markers,
  so measuring is unchanged; wrapper gaps like `space-y` are deliberately not reproduced).
  `chrome.html` order: page hook → header/footer template → real page → default hook.
- Cached per (page, revision, last_published_at, selectors) for 5 minutes (`_CACHE`).
  Failure → `Shell.error`: previews use the preview settings; the sidebar (Sections tab)
  and the Block library name the error.
- Without the mode, `stylesheet_drift` compares a real page's stylesheets with
  `PRBLM_BUILDER_PREVIEW_CSS` for a Block library note.

### The page canvas — `pagecanvas.py` + `PageCanvasPanel` + `page-canvas.js` (2.1)
- Opt-in `PRBLM_BUILDER_PAGE_CANVAS`. A listed page type **with** a StreamField: the
  builder, on that StreamField (`registry.target_field_name` falls back to the first
  StreamField; listed models are enabled even outside `PRBLM_BUILDER_PAGE_MODELS`). One
  **without**: `integration.enable_canvas` makes its first tab a `PageCanvasPanel` holding
  that tab's panels (other tabs and the form class untouched). Decided: pages with any
  StreamField keep the builder + Page tab, no click-to-edit (`docs/plans/v2.1.0-page-canvas.md`).
- `views.page_canvas` (POST, the whole edit form): the steps of Wagtail's own preview view
  (edit handler's form class, `parent_page`, `defer_required_fields`, `save(commit=False)`,
  placeholder title / slug, a realistic tree path for a new page) — written out because
  Wagtail renamed those view classes between 7.0 and 8.1. Rendered with
  `pageshell._render(..., extra={"prblm_canvas": True})` (the page's own exception, not
  "HTTP 500"). JSON `{ok, html}` / `{ok: false, invalid, error}` / `{ok: false, error}`.
- `pagecanvas.markup`: one part per panel of the tab (`parts`); per field, `needles` (text
  case-insensitive, rich text whole + per paragraph, `truncatewords` prefix, image file stem
  in src / srcset / style, href for page / document / URL / e-mail, dates in Django's and
  common formats or `<time datetime>`, related objects by `str`). Element texts computed
  once bottom-up without script / style / svg; innermost match wins, climbing out of inline
  tags; header / footer (selector or guess) left out; first part wins on an element.
  `{% prblm_field obj "name" %}` renders `<prblm-field style="display:contents">` only with
  `request.prblm_canvas` and only for the page being rendered; marked fields aren't searched.
- `page-canvas.js`: polls the serialized form (like Wagtail's preview panel: any widget),
  POSTs, swaps in a new `srcdoc` frame at the old scroll position; the frame is a scaled
  desktop-width window as tall as the canvas (scrolls inside). In the frame: an outline +
  label on hover (`Range` rects for `display:contents`), capture-phase click / submit /
  auxclick prevented. The dialog borrows the part's panel DOM from the sidebar (a comment
  node keeps its place) — fields never leave the form. Failure → `pc-failed`: the sidebar
  full width = Wagtail's normal form, with the note.

### Sidebar, page content around the sections, phones — `sidebar.js` (2.2)
- `sidebar.js` is shared by both editors. `prblmSidebar(root, {showTab, onPhone})`: the
  "‹ Hide" button (`.pb-collapse`) in `.pb-side-head` hides the sidebar (`.pb-collapsed`,
  stored in localStorage `prblm-builder:sidebar`, the same for every page type); the round
  `.pb-show` floating over the canvas's top-left corner (absolute in `.pb-wrap`, no grid
  column) brings it back. The slide is a `grid-template-columns` transition to
  `0 0 1fr` while the sidebar keeps its width and moves by `translateX(-100%)` (same
  timing, so its right edge follows the column: no text re-wrapping); `visibility` hides
  it at the end. Replaced 2.0's bottom-right "Wider preview". `prblmOnResize(el, fn)`:
  a `ResizeObserver` on the canvas area (`.pb-stage` / `.pc-page`) — Wagtail's preview /
  comments panel and its menu change the canvas's width without a window `resize`, which
  was all 2.0–2.1 listened to (previews stayed at the old size until a reload).
- **Phones (< 800px, `matchMedia`)**: `.pb-phone` on the root; the sidebar is hidden and
  opens as a fixed full-screen sheet (`.pb-sheet-open`, `html.pb-sheet-lock`) from the
  bottom bar `.pb-mbar` (`data-pb-sidebar-open="sections|page"`) or `.pb-show`. The
  section toolbar would cover a short section, so on phones the selected section's
  buttons live in the bottom bar (`[data-pb-mbar-sec]`, `paintMbar`); a second tap on the
  selected section opens it; a tapped block is added below the selected section and the
  sheet closes; Sortable is disabled (`setDragging`); the dialog is full screen and can't
  be moved. Phone CSS in builder.css is scoped to `.pb-root` — the Block library reuses
  `.pb-wrap` / `.pb-palette` and has its own phone rules in library.css.
- **Page content around the sections** (`PREVIEW_FROM_PAGE` only):
  `pageshell._content_around` re-parses the rendered page and keeps what's before the
  first slot (`above`) / after the last (`below`) with their ancestors (so it keeps its
  column), minus header / footer (configured selector **and** the guessed top-level ones —
  a header from a template setting is still in the page), scripts, templates, body-level
  SVG sprites; blank → `""`. `views.page_around` (POST) renders it from the unsaved form
  like `page_canvas`, with the StreamField dropped from the POST (`<field>-count=0`, field
  not required) so a half-filled section can't block it, and the real (possibly empty)
  title put back after the placeholder. builder.js polls the form without the stream
  fields, shows the parts in `.pb-around` hosts (fitted like sections, in the gap / overlap
  order: header, above, sections, below, footer), read-only; a click opens the Page tab.

### Demo content engine — `demo.py` (0.7)
`demo.build(block, name, real=True) -> (value, page)`, used for new sections
(`layout.new_block_value`), canvas / thumbnail / library previews and the ⚙ defaults.
Built-in blocks keep their own explanatory `default`. For every other block, **per field**
(`_pick`, recursing through Struct / List / Stream blocks):
1. **`preview_value`** as the developer wrote it (`block.meta.preview_value`, may be partial).
2. **Real content** — `real_instance(name, block)`: the best-filled instance of the same
   block (`registry.block_key`: the class path; Wagtail's generic classes fall back to the
   name) on **live** pages, skipping sections the plugin seeded and nobody changed, and
   only if it passes `clean()`. Also returns its page (context for blocks reading page
   fields). The index (`_index`, `PRBLM_BUILDER_INDEX_SCAN_LIMIT` pages/model; 0.7–0.9 cached it
   60s, since 0.10 `_cached(key, fn, depends=…)` rebuilds only when a stamp changes — live
   page count + newest `last_published_at`, SeededSection / image / document count + max
   id, each checked at most every `STAMP_EVERY` = 2s per process)
   also gives `usage(name, block)` for the Block library. Empty fields fall through.
3. **The field's default** (a `ListBlock`'s made-up default of empty items doesn't count).
4. **Generated** (`generate`): neutral text from help text (when it's a short name for the
   field) or label, sized by block type / `max_length`, numbered in lists; images by role
   (`_image_role`: wide / square / photo) and shape from the library (`_image_catalog`:
   size, SVG, transparency), else a role-shaped placeholder in the "Builder placeholders"
   collection; link-like structs (`_link_choice`: a ChoiceBlock whose choices name sibling
   destination fields) get one type + its value (a live page, else `/`); lists 3 items or
   `min_num`, ≤ `max_num`; required documents a PDF / any / an example file.
Then `validated()` runs `clean()`; failing fields fall back (generated → a common shape
that passes a pattern, `PATTERN_CANDIDATES` via `_pattern_value` (0.9) → empty → the
struct's dropdowns reset). Real instances are ranked by `_score` = (filled fields incl.
nested, images, stored length) (0.9; was length only). `problem()` names the failing field for the Block library.

**Seeded sections.** (0.9.1: `cleanup.py` — a page's `pre_delete` collects its section ids
from content and all revisions and, on commit, removes the records no other page or revision
still contains (`icontains` on StreamFields and `Revision.content`; a copied page keeps the
ids); `manage.py prblm_builder_cleanup` does it for all records.) `layout.reconcile` records each seeded section (and copies of untouched
ones) in `SeededSection(section_id, value_hash)` — `content_hash` ignores ⚙ settings, ids and
rich-text keys. `previews.is_unedited` compares against the recorded hash; sections seeded
before 0.7 fall back to `legacy_unedited` (default / preview value / 0.6's generator, kept in
`previews.py` only for this).

**Trim for display** — `previews.trim_for_demo()` shortens long rich text (~80 words) and
text (~360 chars) for the Block library and palette thumbnails (`&trim=1`). The canvas shows
a new section untrimmed — exactly what's saved.

### Block library (demo page) — `views.demo` + `demo.html`
An admin-only page (`/admin/page-builder/demo/`) listing every previewable block grouped,
each with a live demo preview (same engine as the builder). Reachable from Settings →
*Block library* and a link injected into the editor header's top-right strip (that link
is an admin tweak — off with `PRBLM_BUILDER_ADMIN_TWEAKS = False`). Gated by
`PRBLM_BUILDER_DEMO`.

Since 0.2 the view test-renders each block server-side (`views._preview_problem`); blocks
that raise, render no text/media (`_is_blank`) or whose demo content fails their own
validation (0.7) are listed in a collapsed "Couldn't preview" section with the reason
instead of as an empty/red card. They stay in the palette. Since 0.7 each card shows
"Used on N pages" (live pages, `demo.usage`) with an All / Used / Not used filter; search
covers descriptions; with several Wagtail Sites (0.9: only then) the **Preview as** tabs
(`sites.library_choices()`, a dropdown above `SITE_TABS_MAX` = 5) add `&site=<hostname>` to
the previews and scope usage. Blocks and groups are ordered by usage (`registry.order_by_usage`,
`PRBLM_BUILDER_BLOCK_ORDER`), also in the Layout sidebar (`views._palette(stream_block, site)`,
the page's site on multi-site projects).

### Admin section — `wagtail_hooks.py`
A **Prblm Builder** sidebar section (`SubmenuMenuItem`; its name is `PRBLM_BUILDER_MENU_LABEL`, "Page builder" before 2.2) whose items come from the
`register_prblm_builder_menu_item` hook: the core adds *Block library*; the blocks app
adds *Theme* and *Header & footer*. Items that depend on a setting use a `MenuItem`
subclass with `is_shown()` — Wagtail builds menus once, so returning `None` from the hook
would be cached forever.

### Built-in blocks — `prblm_builder/blocks/` (optional app, 0.3)
- **Opt-in app** `prblm_builder.blocks` (label `prblm_builder_blocks`); system checks
  require `wagtail.contrib.settings` and `prblm_builder`. The core never imports it.
- **21 blocks** in `sections/` (site, heroes, content, conversion, media, utility), sharing
  `sections/base.py`: `LinkBlock` (label + page *or* typed address, `.href`),
  `BackgroundBlock` (light/muted/dark/brand), `AnchorBlock`, `IconChoiceBlock`.
  `builder_blocks(exclude, only)` returns `[(name, block)]` for a StreamField.
- **Explanatory defaults** live in the blocks' own field defaults, so they appear wherever
  a block is added. `demo.build` returns `block.get_default()` for built-ins (never
  real-site content or synthesis).
- **Self-contained assets.** Every block template calls `{% prblm_assets %}`, which emits
  the stylesheet, the Theme's CSS variables and the small script **once per request**
  (flag on the request). `blocks.css` is scoped to `.pbk*` classes; colours/shape are
  `--pbk-*` variables. Font: `font-family: var(--pbk-font, inherit)` plus a
  zero-specificity `:where(html)` system-font fallback, so any site font wins.
- **Theme** (`ThemeSettings`, a Wagtail site setting) → `theme.css()` → `:root{--pbk-…}`;
  values are validated (hex colours, font lists stripped of `;{}<>\`).
- **Headers & Footers** (0.4; 0.3 had a single per-site `SiteChrome`): `SiteHeader` /
  `SiteFooter` snippet models (name, `is_default`, one block each, pre-filled), listed under
  Prblm Builder. Canvas resolution lives in core `prblm_builder/chrome.py`:
  `prblm_builder_chrome_for_page` hooks first (the blocks app answers for Builder pages
  from the page's `header_choice`/`footer_choice`: default / custom / site template /
  none), then the template setting, then `prblm_builder_chrome` hooks (site default).
  `{% prblm_header %}` / `{% prblm_footer %}` follow the same rules; an optional name picks one.
- **Designs** (2.2): `HeaderBlock` / `FooterBlock` have a `design` `DesignChoiceBlock`
  (in `builder_settings`; declared before `background` — Wagtail 7.0 and 8.1 order
  children differently otherwise and the migration only matches one of them). Their
  `Meta.prblm_designs = "design"` (+ `prblm_design_notes`) is read by
  `registry.designs()` for **built-in blocks only** (a public option would be a 2.x
  promise): the palette (`views._palette_items`, `data-design` → `new_section?design=`)
  and the Block library list one entry per design; `registry.with_design` sets it on demo
  content (`preview` / `new_section` `?design=`). Adding a Header / Footer: the snippet
  viewsets' `add_view_class` (`blocks/wagtail_hooks.DesignCreateView`) renders
  `design_gallery.html` until `?design=` is given, then the normal form with
  `models.chrome_content(kind, design)`. Design values are stored in content — never
  rename one, only add.
- **Live preview on the Header / Footer form** (2.2): `blocks/panels.ChromePreviewPanel`
  (in `SiteHeader` / `SiteFooter.panels`) + `chrome-preview.{js,css}`: posts the form's
  `content-*` fields (or `site_template`) to `blocks.views.chrome_preview` (admin URL
  `prblm_builder_blocks_chrome_preview`, needs add / change permission; only registered
  site templates) — debounced on input / change and on DOM changes (blocks added /
  moved) — and shows `previews.frame(...)` in an iframe at 1280 / 834 / 390, scaled.
  Click → the form field whose value is that text (or the longest value inside it).
  The panel's section is sticky below `.w-slim-header`. Chosen over editing headers on
  the page canvas (a Header is shared by many pages and saves apart from the page).
- **The site's own templates as Headers / Footers** (2.2): the template settings take one
  path or `{name: path}`; core `chrome.templates()` / `all_templates()` (global + every
  `PREVIEW_SITES` entry) / `is_registered()` — only registered paths are ever rendered
  from a stored choice or a URL (`preview?chrome=…&site_template=` 404s otherwise).
  `SiteHeader` / `SiteFooter.site_template` (blank = built from a design): its form
  drops `content` and shows a template dropdown instead (decided from the instance, or
  from the POST data); `render()` renders the template. The Add gallery has a card per
  registered template (`?site_template=`). Builder pages store which one in
  `header_site_template` / `footer_site_template` (dropdown value `site:<path>`; an empty
  one — chosen before 2.2 — means the first). With several, `chrome.template_name()` (the
  canvas of the site's own page types) asks the internal `PICK_HOOK`: the blocks app
  answers with the site-default Header's template when it's a registered one, else the
  first — a built-in default never replaces the site's template there (the live page's
  own template decides what it shows; `{% prblm_header %}` in it follows the default).
- **Builder page extras** (0.4): `PRBLM_BUILDER_PAGE_PARENTS` appends BuilderPage to the
  listed types' `subpage_types` at startup (resetting Wagtail's `_clean_subpage_models`
  cache to `None`). `PRBLM_BUILDER_PAGE_EXTRA_BLOCKS` is applied through
  `BuilderBodyField`, whose `deconstruct()` always reports the built-ins only — so a
  site's extra blocks never trigger a migration in the installed package.
- **Builder page** (`BuilderPage`): all 21 blocks; renders a standalone HTML document
  (`builder_page.html`: site header, sections, site footer) so it works without any site
  templates; overridable by path. `PRBLM_BUILDER_PAGE_TYPE` sets `is_creatable` at startup.
- **Settings pages live under Prblm Builder, not Settings:** registered with Wagtail's
  settings registry (edit view, per-site values, permissions) with names prefixed
  `prblm-builder-`; a `construct_settings_menu` hook removes them from Settings.
- **Images / icons:** `{% pbk_image %}` renders a rendition, or an inline SVG placeholder
  labelled with purpose and size; icons are inline SVG from `icons.py` (drawn for the
  plugin, no third-party licence).
- **Name clashes:** a site block and a built-in block can share a name (`hero`). The
  Block library and the real-content index key blocks by *(name, is_builtin)*; library
  previews of built-ins pass `&builtin=1`.

### Settings — `settings.py`
One small reader function per `PRBLM_BUILDER_*` setting, each with its default; the rest
of the code only calls these (never `django.conf.settings` directly). See §6.

---

## 3. The journey (chronological)

1. **MVP** — a standalone full-screen builder: palette of discovered blocks, SortableJS
   drag canvas, per-section preview iframes, its own Save → draft revision. Reached from an
   admin menu item + "Edit layout" buttons on pages.
2. **Phase 2 — integration & refactor (in the host site):**
   - Moved the demo/Block library into the plugin so the builder and demo share one content
     engine.
   - Added the builder as a **Layout tab** in the normal editor.
   - In the host site, removed a `page_style` select in favour of real blocks (a data
     migration converted existing pages — see the migration bug below).
3. **Layout-tab refinements:**
   - Removed the standalone entry points (menu item, Edit-layout buttons) — layout lives in
     the tab.
   - Removed *all* in-tab chrome (Preview / New-tab / Edit-content / Save buttons) and wired
     **ride-along save** so the page's own Save/Publish saves the arrangement.
   - Auto-attach the tab to every block-based page model (`integration.py`); dropped the
     host model's manual wiring.
   - Support the Layout tab on **brand-new unsaved pages** (model-scoped `builder_new`).
   - Render the canvas at **desktop width scaled to fit** (was showing the mobile layout);
     "Wider preview" toggle, draggable palette/canvas divider.
   - Made the tab use the **full editor width** (un-cap Wagtail's `.w-form-width`) but only
     when no side panel is open, so the native Preview panel sits beside it instead of being
     overlaid.
   - **Undo/redo** (Ctrl/⌘+Z, Ctrl/⌘+Shift+Z) over add/move/delete/duplicate.
4. **Block library polish:** full-width previews; real site content instead of filler;
   display-only text trimming; device toggle resizes the whole card and centres it; group
   titles follow the card width.
5. **Canvas rendering fixes** (the long tail — see bug notes): X-Frame-Options, lazy images,
   iframe default height, `documentElement.scrollHeight` inflation.
6. **Cleanup + portability:** removed dead code (`new_page`, `is_enabled`), capped the demo
   scan, rewrote the README.
7. **Extraction** to this standalone repo.
8. **v0.1.0 release** — moved to Wagtail 8.1 / Django 6.1, bundled test project + CI, MIT
   license, preview view hardened (bad params → 404, stored sections need edit permission).
9. **v0.2.0** — first install in a second project showed a reusable *link* block in the
   Block library with no preview. Fixed generically rather than by path: the library now
   lists only the palette's blocks (top-level blocks of builder-enabled page fields);
   blocks can opt out with `Meta: builder = False` or `PRBLM_BUILDER_EXCLUDE_BLOCKS`
   (name or class); unpreviewable blocks go to a collapsed "Couldn't preview" list. Added
   settings: SEED_NEW_BLOCKS, CANVAS_WIDTH, PLACEHOLDER_IMAGES, LIBRARY_SCOPE,
   ADMIN_TWEAKS; header/footer get the page. Lesson: an "empty" new block must use `""`
   for text fields — Wagtail's `get_default()` is `None`, which renders as "None".
10. **0.3 (plan in `docs/plans/v0.3.0.md`)** — removed SEED_NEW_BLOCKS again (saving empty
    blocks made no sense; demo content + a "Not edited yet" badge is safer); added the
    "Page builder" admin section; built-in blocks app. Lesson: Wagtail builds admin
    menus once — a menu hook that returns `None` based on a setting is cached forever;
    use a `MenuItem` subclass with `is_shown()`.
11. **0.4 (plan in `docs/plans/v0.4.0.md`)** — feedback from a real project: save banner + "Save draft
    now" with a placeholder title, arrangement kept after a failed save; foldable groups;
    reusable Headers/Footers with per-Builder-page choice (data migration from 0.3);
    Builder page placement + extra blocks settings. Lessons: Wagtail's snippet add view
    builds forms without an instance, so a callable StreamField default reaches the widget
    raw (seed `form.initial` from a fresh instance); reset `_clean_subpage_models` to `None`,
    never delete it; browser-test JS flows with Playwright + system Chrome
    (`channel="chrome"`) against a throwaway dev server.
12. **0.5 (plan in `docs/plans/v0.5.0.md`)** — easier editing in the Layout tab: Wagtail `preview_value` /
    `description`; built-in links with a *Link to* switch (telepath `StructBlockDefinition`
    subclass, `link-block.js`); ⚙ section settings (`Meta.builder_settings`, core
    `BuilderSettingsMixin` → Wagtail 8.1 `form_layout` settings area; popover; `?settings=`
    preview override; only changed keys sent; validated per field in `reconcile`);
    same-page copy/paste + right-click menu; sidebar Sections | Page tabs
    (`prblm_builder_page_options` hook, `builder_layout_panels` hidden fields). Bugs found:
    the Layout tab used the **published row, not the latest draft** (the long-open question —
    fixed with `get_latest_revision_as_object()` everywhere); "Not edited yet" broke after a
    form save (`""` vs `None`, `data-block-key`). Lessons: block **default values are part
    of the migration description** (changing defaults needs a migration, unlike adding child
    fields to a StructBlock subclass); Wagtail 8.1 **auto-saves drafts** on form changes —
    Layout changes trigger it; hide a StructBlock child via its `data-contentpath` element.

13. **0.6 (plan in `docs/plans/v0.6.0.md`) — Layout first, tabs in sync, two-column forms, examples.** The Layout tab
    is inserted first. Tab sync: ⚙ ↔ Content-tab inputs via `<field>-N-id` /
    `<field>-N-value-<name>`; after structure changes on a saved page, opening Content waits
    for `w-autosave:success` and reloads onto `#tab-content`; opening Layout after Content
    edits refreshes the previews. `form-columns.js/.css` (global admin hooks) lay out forms
    marked `pbk-form` (built-in blocks' `form_classname`, Theme `MultiFieldPanel`
    classname). `docs/EXAMPLES.md` mirrors `tests/examples/`. Lessons: with Layout first the
    iframe loaded at once and wrote hidden fields → an auto-saved draft on every open (now
    only after a real change); the panel script ran before the Content tab was parsed (wait
    for DOMContentLoaded); `form_classname` **replaces** `struct-block`; `.w-field` is
    inline-block (stretch it); an empty ListBlock has no `[data-contentpath]` children;
    model-form field panels contain their own `[data-contentpath]`.
    Feedback round before release: the two-column layout moved to **CSS** (`:has()` for
    long / grouped fields, container queries for narrow forms) because the JS version
    flickered (one field per row for ~100 ms on each new block); JS only marks unpaired
    fields, straight from a MutationObserver + ResizeObserver (a window `resize` fires
    while Wagtail's sidebar is still animating). The setting became the boolean
    `PRBLM_BUILDER_SITE_BLOCK_COLUMNS` (`True` used to mean "builtin" — confusing). The
    sidebar stopped remembering the Page tab. **CSS isolation:** blocks.css was already
    scoped to `.pbk…`; the other direction is a shield — `.pbk :where(*:not(svg, svg *))
    {all:revert}` (+ `.pbk:where(*)` for the root) at one class of specificity *before* the
    block rules — checked by screenshotting all 21 blocks with and without a hostile site
    stylesheet (Tailwind preflight + global element rules): identical, and identical to
    before. SVG is excluded because `revert` drops presentation attributes. Builder pages
    load the site's CSS/JS only when needed (`chrome.needs_site_assets`). Canvas assets got
    `?v=<version>` (`{% prblm_static %}`).
    **Fixes from testing on a real site** (plan `docs/plans/v0.6.0-fixes.md`): the site's
    CSS/JS were linked with `build_absolute_uri`, and Wagtail's preview request carries the
    Site record's host (`localhost:80`) → unstyled header/blocks in the preview panel; now
    root-relative (`previews.asset_urls`). The canvas trimmed a new section's text while the
    full text was saved → trim only with `&trim=1` (library, thumbnails). Header frames were
    sized from `body.firstElementChild` = the built-in header's `<link>` (0px → 150px
    default) → `chromeHeight()`. Blocks were keyed by **name** everywhere (real-content
    index, library dedupe) — a site block added to the Builder page as `hero1` (vs
    `hero_section_home` on HomePage) got generated demos, empty snippets, no thumbnail and a
    duplicate library entry → `registry.block_key` (class path; Wagtail's generic classes
    fall back to the name). Generated demos failed third-party validation
    (wagtail-link-block's hidden `custom_url` has a URL validator: no visible error, page
    didn't save) → `synth_demo` validates and empties failing fields; URL/phone/anchor
    fields and snippet choosers get sensible values. Reproduced on a sandbox copy of the
    host site's DB (never the real one).

14. **0.7 (plan in `docs/plans/v0.7.0.md`) — safe demo content, previews that match the
    site, editor polish.** From testing 0.6 in a multi-site project (Tailwind + Alpine, fixed
    header, ~30 StructBlocks, wagtail-link-block). **Demo content** moved to `demo.py` and
    is chosen **per field**: partial `preview_value` → real content of the same block class
    from **live** pages (skipping the plugin's own untouched demo sections, validated) →
    field default → neutral generated text sized by field type / `max_length`, role-based
    images (wide raster for banners, square / SVG / transparent for logos; placeholders of
    the right shape in a "Builder placeholders" collection), one consistent link per
    link-like struct (a ChoiceBlock whose choices name sibling fields), list sizes from
    `min_num` / `max_num`; then `clean()` with per-field fallback. **`SeededSection`** (the
    core app's first model) records each seeded section's content hash: "Not edited yet"
    and the no-self-borrowing rule use it; 0.6 seeds fall back to comparing with 0.6's
    generator (kept in `previews.py` for that only). **Previews:** shared `frames.js`
    measures visible in-flow children (fixed elements count for chrome at the top; zero-size
    wrappers are looked into), frames keep a `PRBLM_BUILDER_CANVAS_HEIGHT` viewport (vh) and
    the host clips to the measured part (translateY when a preview template adds space
    around the section — `<template data-prblm-start/end>` markers); empty chrome hides; refit
    on images / fonts / DOM changes. `sites.py` = per-site settings; `PREVIEW_TEMPLATE`
    renders sections inside the site's own base template; dict entries for CSS/JS. Builder
    pages pad `<main>` by a fixed header's height. **Editor:** drop-in-place isn't a change;
    ⚙ number inputs + as-you-type checks (`check-setting/` endpoint); no empty choice with a
    default; publish warning for "Untitled page N"; Block library used / not-used filter and
    "Used on N pages"; forms one column below 720px. Lessons: Wagtail gives a `ListBlock` a
    made-up default (one item of empty fields) — treat an all-blank default as none; a site
    rule `html,body{height:100%}` made every section as tall as the frame once frames kept a
    tall viewport (the plain shell forces `height:auto`); a built-in header frame starts
    with its `<link>` (measure visible children, not the first one).

15. **0.8 (plan in `docs/plans/v0.8.0.md`) — follow-up from the same multi-site project.**
    0.7 worked there with settings + preview templates + the chrome hook alone. Added:
    margin merging between canvas sections (the last visible difference: margins added up
    instead of collapsing — `edgeMargin` + `applyGaps`, skipped inside flex/grid wrappers);
    the `prblm-canvas` marker and `PRBLM_BUILDER_REDUCE_MOTION` (scroll-reveal never fires in
    a scaled, unscrolled frame); `body_attrs` / `html_attrs` (global + per profile, also on
    Builder pages; ignored in template mode); `PREVIEW_SITES` keys by site name and wildcard
    with a fallback warning (hostnames differ per environment); a release workflow that
    attaches the wheel to the GitHub release; `docs/PREVIEWS.md`, the setup walkthrough the
    tester had to work out alone. Second round before release: previews make links / forms
    inert (`INERT_LINKS_JS`, default action only — script handlers still run); the
    selected section shows its margins as bands (`drawSpace`); kind pills (All · Built-in ·
    Your site's) in both sidebars, search ignores them; Block library card header grey with
    usage top-right; the Site switcher appears with any multi-Site project and scopes
    `demo.usage(…, site)` (+ "All sites"); `chrome.source()` tells the Page tab where the
    canvas's header/footer really comes from — it used to name the template setting even
    when a page type's `prblm_builder_chrome_for_page` hook decided (a landing page with
    its own header), sending editors to the wrong file.

16. **0.9 (plan in `docs/plans/v0.9.0.md`) — installed on an existing Wagtail 7.0 / Django
    5.2 site.** It needed four patches there: a Wagtail 8.1-only import (`BlockGroup`), the
    telepath module path, and a migration depending on Wagtail 8's `0098_apitoken` and
    reading `settings.WAGTAIL_PAGE_MODEL`. The package pinned `wagtail>=8.1` and
    `Django>=6.1` because those were the latest versions, not because the code needed them
    — the test suite passed on 7.0 with the patches (and on 6.3 except description /
    preview_value). Now: `compat.py`, migrations on `0094_alter_page_locale`, `wagtail>=7.0,<9`
    only, CI on 7.0, a test guarding migration dependencies. Lesson: **pin the oldest
    version you test, not the newest you have**, and lower `makemigrations`' wagtailcore
    dependency by hand. Canvas: transparent headers and negative-margin overlaps (above) —
    the real site's white header text vanished on the canvas strip and "pull-up" boxes lost
    their headings; the root bug was `edgeMargin` merging with `max()`, which drops a
    negative margin. Also: usage order, Preview-as tabs only with 2+ Sites, `"all"` scope = page types only,
    `request.is_prblm_preview` for analytics tags, pattern-shaped demo values. Removed the
    leftover standalone builder (own Save + "new tab" view, unlinked since 0.2) — one save
    path only. A "refresh demo content" action for untouched sections was built and dropped
    before release: sections already on a page may hold real content, so nothing refills
    them. Lesson from the same round: renaming `measure` → `measureFrame` in `builder.js`
    missed the thumbnail code, whose `try/catch` hid the ReferenceError — a test now checks
    the name.

17. **0.10 (plan in `docs/plans/v0.10.0.md`).** Publishing an "Untitled page N" "did
    nothing": the check used `window.confirm()`, which browsers answer "Cancel" silently once
    "don't allow more dialogs" is ticked — now an in-page question (Rename it / Publish
    anyway). Layout being the first tab meant every save reopened Layout: the current tab
    is stored at submit (sessionStorage) and set as the URL hash by an inline script in the
    Layout panel *before* Wagtail's tabs start (no flash). The Content tab is covered
    ("Loading the new sections…") from the moment it's shown until the reload, instead of
    showing stale sections. Canvas: padding bands (`measure().pad`, green) next to the
    margin bands; a "N sections still have demo text — Fill them in" bar. Decided to keep
    demo content to published pages only (drafts can be unfinished / private). The
    60-second cache of real content (rebuilt by the next request after a minute, per
    process, even when nothing changed) became change-based: a cheap stamp query (≤ every
    2s) and a rebuild only after a publish / unpublish / delete — new content shows at
    once, quiet sites never rescan. A stored per-page index (updated on publish) was
    considered for very large sites and left for later. Content → Layout sync only reloaded
    existing frames (sections added / deleted in the Content tab never appeared) and did
    nothing without auto-save: now a fingerprint of the stream's form fields detects any
    Content-tab change; with auto-save the canvas waits for an auto-save that finished after
    the last edit (an earlier one — e.g. of a deleted block — can miss a later text edit),
    clears the form's `_pb_layout` (so an old order can't override the Content tab) and
    reloads; without auto-save a bar asks to save.
- **0.11.0 — field reports from three sites (all on 0.10.0).** Most problems shared one
  rule in `demo.py`: *empty means missing* (`_get` → `_is_empty`), so fields a
  `preview_value` or real section left empty on purpose got filled — a dropdown-less link
  block got 2–3 destinations (fails, then `_repair` empties all of them), optional
  prefix/suffix became "Bef"/"Afte", and `_all_blank([])` threw away `default=[]`. Now a
  field a source *gives* is used as given (`_get(..., keep_empty=True)`); only left-out
  fields are filled. Also: link structs without a dropdown (≥ 2 optional destination
  fields incl. a page/document chooser) get one destination; Wagtail's `ImageBlock` (a
  StructBlock whose value is an `Image`) is treated as a leaf in `_pick`, `_repair` and
  `_trim_walk`; overridden `get_preview_value()` counts as a preview value; chooser lists
  drop `None`/repeats; `TableBlock` gets a table (needs `table_header_choice`). The real
  bug: `LayoutBuilderForm.clean` put the reconciled value into `cleaned_data` *after*
  Wagtail had validated the field, so invalid demo content was saved — it's now validated
  (`clean_deferred` for drafts where Wagtail has it; 7.0 validates drafts fully) and errors
  name the section. `enable_model` used `getattr(model, "edit_handler")`, so a child page
  type inherited the handler made for its parent (with the parent's panels): handlers we
  make are marked (`_prblm_made_for` / `_prblm_base`) and a child builds its own. Silent
  `except Exception` in previews, hooks and `autoenable` now log to `prblm_builder`.

- **1.0.0 — stable.** Small finishing work only; the big next step (one editor instead of
  separate Layout and Content tabs) was deliberately left for 1.1 (opt-in) so 1.0 could
  ship what three sites already run. Decided with the owner: drop 0.6's generator and
  "Not edited yet" guesswork (all sites started on 0.7+); keep Wagtail 7.0+; a red bar only
  when saving would fail (cosmetic tweaks: console); deprecations keep working until 2.0
  (`settings.RENAMED_SETTINGS` + check W002); the compatibility promise lives in
  UPGRADING.md. The canvas used to fall back to *any* form (`main form`, `form`) when it
  couldn't find Wagtail's edit form — it now uses only the form around its own frame (or
  `form[data-edit-form]`), so a changed Wagtail can't make it write into the wrong form.
  Python 3.15 added; Wagtail emits a 3.15 `DeprecationWarning` (`os.path.commonprefix`)
  that CI ignores by message.

- **2.0.0 — one editor.** The owner wanted the plugin *lighter*: instead of 1.1's opt-in,
  the Layout and Content tabs became one editor, with no setting to bring back two tabs
  (keeping both would have kept all the sync code). Decided in interviews
  (`docs/plans/v2.0.0.md`): the merged tab keeps the name "Content" and comes first;
  non-section fields go to the sidebar's Page tab (every model); a section opens in the
  left sidebar (~440px, resizable, remembered) — a dialog would hide the canvas while
  typing; ✎ / double-click / right-click "Edit…"; edits apply live, only a Back button;
  undo covers field edits one step per field; ⚙ settings join that panel as "Section
  settings"; reuse Wagtail's own form for the fields. The big technical choice (Q2): drive
  Wagtail's StreamField JS instead of reconciling — a spike showed its API
  (`insert`/`moveBlock`/`deleteBlock`, `getState`/`setState`, `get_form_state` on the
  server) is the same on 7.0 and 8.1, and the one version difference (7.0 has no
  `rootBlock`) is covered by hooking telepath's StreamBlock. That removed `layout.py`, the
  hidden `_pb_layout` / `_pb_initial` fields, the outer iframe (`builder.html`, `?embed=1`),
  tab sync and auto-save waiting, the "Save draft now" banner + "Untitled page" title, the
  "can't save" bar, the `check-setting` endpoint and the ⚙ popover. Section previews are
  now POSTs of the section's current form fields shown with `srcdoc`. Also: the Block
  library's leftover-demo-text problem was fixed **field by field** (`SeededSection.
  field_hashes`; a partly edited demo section lends only the fields someone changed), each
  library card says where its example comes from, and the tests were regrouped by
  feature. Found on the way: 1.x's device-width toggle had no visible buttons (dead code;
  removed). After the owner tried it in the sandbox, the section editor moved from the
  left sidebar into a **centred dialog** over the dimmed page (the owner didn't want it
  in the sidebar the palette already uses), with Content / Settings tabs and two columns for every block. Also
  decided then: the plugin leaves Wagtail 8.1's **auto-save** alone (it now saves builder
  changes as they happen, which surprised the owner) and the docs tell sites to set
  `WAGTAIL_AUTOSAVE_INTERVAL = 0` to save only on Save draft / Publish. A second round:
  the builder follows Wagtail's light / dark theme (it was light only), the dialog is 60% of
  the screen (720–1100px) and at most 85% tall, the Page tab's title is a normal field,
  Wagtail's guide lines are quiet in the dialog (no section-wide line; faint grey, a bit
  stronger for the group being edited), and the sidebar lost its scrollbar (the search
  box overflowed: Wagtail's input styles reset `box-sizing`). Lesson: the 2.0 CSS rewrite
  scoped everything to `.pb-root` and silently broke the Block library page, which isn't
  inside one — it now has `library.css`; check the library in a browser after CSS changes.
  Then: the dialog can be moved and resized (title bar; grips on every edge), kept until
  reload. Gotcha: the builder is `inert` while the dialog is open, and inert elements are
  skipped by `elementsFromPoint` — the wheel-over-backdrop scrolling matches the canvas /
  sidebar by their rectangles instead.
- **2.1.0 — a second site report (settings only, no site code).** On a Tailwind + Alpine
  site whose fonts are inlined with `{% include %}` in `base.html`, whose prose blocks get
  their column from the page template and whose header/footer are written into
  `base.html`, settings alone couldn't make the canvas match. Decided in an interview
  (`docs/plans/v2.1.0.md`): an **opt-in** real-page mode (`PRBLM_BUILDER_PREVIEW_FROM_PAGE`,
  off by default to keep the 2.x promise), header/footer guessed with selector overrides,
  editor = latest draft rendered once, library = newest published page of the type used
  most, failures fall back and say so; plus a `{"template": …}` CSS entry and a drift note
  for sites without the mode. Block library bug: blocks were keyed by name, so two
  different `hero_section` blocks on two page types showed as one — now one entry per
  `block_key` (`registry.library_entries`), clashing names labelled with the class, card
  URLs naming model + field + block. Also "Can be added on" + a page-type filter, and the
  page types without the builder (Block library list + a `HelpPanel` at the top of their
  editor, `integration.note_model`; their handler is rebuilt with `clone_kwargs()` so the
  site's tab options stay). Gotchas: rendering for the shell must not mutate the caller's
  page (copy it); a page template error only reaches us through `got_request_exception`.
  The "Page canvas" for pages without a StreamField (report item E) was planned as 2.2 and
  then built on the same branch and released with it as 2.1.0 (`docs/plans/v2.1.0-page-canvas.md`): listed page
  types without a StreamField show the whole page; fields are found by value, no template
  changes. Gotchas: Wagtail's date fields have a fixed width (overflowed the Page tab);
  focusing a date field opens its picker (the dialog focuses itself then); a dev server
  run with `--noreload` keeps old templates.
- **2.0.1 — first site upgrade.** A site's report found: the image-field layout's
  `.chosen{display:flex}` beat Wagtail's `.chooser.blank .chosen{display:none}` (same
  specificity, loaded later) — scope such rules to `:not(.blank)`; the scrollbar fix
  (`.pb-palette{overflow-x:hidden}`) cut off Wagtail's panel fold arrows, which sit in a
  gutter left of the panel — the Page tab now puts them inside the heading row; the
  chrome note for a `chrome_for_page` hook claimed "not shared" when the hook rendered the
  shared template — the hook can now return `chrome.Shared(html, template=…)`. Lesson:
  test the Page tab with a `collapsed` panel and empty choosers, not only filled ones.
- **2.2.0 — the editor in use (2026-12-27).** From testing 2.1 in the sandbox:
  previews didn't re-fit after closing Wagtail's preview panel (only window `resize` was
  watched); editors wanted to hide the sidebar on both editors; a mixed page (Articles:
  title + intro + sections) showed its title and intro in Wagtail's preview but not on
  the canvas (the shell kept only header / footer / wrappers); and nothing worked on a
  phone. Decided in an interview (`docs/plans/v2.2.0.md`): ResizeObserver; one hide
  button for both editors, remembered; the page's own content around the sections shown
  read-only, live, click → Page tab; a phone layout below 800px with a bottom bar and
  full-screen sheet / dialog. Gotcha: on a phone the floating section toolbar covered short
  sections (a test tap hit Copy) — moved into the bottom bar.

---

## 4. Key decisions (and why)

- **Drive Wagtail's StreamField JS (2.0) — after years of not doing it.** Until 1.x the
  Layout tab wrote intent to hidden fields and the form reconciled it on save, because
  driving the StreamField widget looked fragile across versions; the cost was `body`
  edited in two places, kept in sync by ids, an `_pb_initial` set, auto-save waits and
  reloads. Merging the tabs made that cost pointless, and a spike showed the StreamBlock
  API the builder needs is identical on Wagtail 7.0 and 8.1. The risk that remains (a
  future Wagtail changing it) is contained: the builder then shows Wagtail's own
  StreamField editor, so nothing can be saved wrong.
- **Scaled iframes over a real-width canvas.** The editor column is far narrower than a
  page, so sections rendered their mobile layout. Rendering at desktop width (1280px by default, `PRBLM_BUILDER_CANVAS_WIDTH`) and CSS-scaling shows
  the true desktop layout in the available space. Wagtail's own Preview remains the
  full-size preview.
- **Real content first, synth as fallback.** A real instance carries real images + copy and
  its page context, which fixes empty hero bands and missing images in one move. Synthesis
  covers blocks used nowhere yet.
- **Auto-attach from `ready()` over a mixin.** Host projects shouldn't have to edit each
  page model. Defensive so it can never break the admin.
- **Select blocks by how they're used, not by where their files live (0.2).** Every
  Wagtail project shares one structure: a page's StreamField lists the top-level
  sections; fragments (links, buttons) live inside them. So "a section" = a top-level
  block of a builder-enabled page field. Path-based rules (template prefixes) are too
  project-specific; the opt-out lives on the block (`Meta: builder = False`) or by class.
- **Built-in blocks as an opt-in app, not part of the core (0.3).** The plugin's main
  value is working with a site's *own* blocks; the starter blocks are a convenience for
  new sites and demos. Keeping them in a separate app means sites that don't want them
  get no extra tables, menus or page types.
- **Self-contained styling over Tailwind/Bootstrap (0.3).** Built-ins must look right on
  any site without a build step and without fighting the site's CSS: prefixed classes,
  CSS variables, assets emitted by the blocks themselves.
- **Site-wide header/footer via a hook (0.3).** The core shows a canvas header/footer but
  can't know about the blocks app; a hook keeps the dependency one-way.
- **No settings for where models/templates/static live.** Django's app registry,
  template loaders and staticfiles finders already find them uniformly; settings for
  paths would only add ways to misconfigure. Settings cover *which* and *how*, not *where*.

---

## 5. Bugs fixed & lessons (the valuable part)

- **`X-Frame-Options: DENY`** blanks admin iframes → decorate framed views with
  `@xframe_options_sameorigin`.
- **SortableJS native HTML5 DnD is unreliable** (and hard to test) → `forceFallback: true,
  fallbackOnBody: true`.
- **Django `{# … #}` comments only work on ONE line.** A multi-line `{# #}` renders as
  visible text. Use `{% comment %}…{% endcomment %}`. (Hit twice.)
- **Data migrations must read soon-to-be-removed fields via the HISTORICAL model**
  (`apps.get_model`), not `from app.models import Model`. The live model no longer has those
  fields, so `getattr(p, "field", default)` silently returns the default and the migration
  converts nothing — then a later migration drops the columns and the data is gone. It can
  appear to work the first run only because the model still had the fields at that moment.
  If you also need Wagtail Page methods (`save_revision`/`publish`) the historical model
  lacks, read old fields via `apps.get_model` but load the same pk through the real model to
  write + publish. Always test a data migration from the *pre-migration* DB state.
- **Wagtail migration ↔ revision sync.** A data migration that sets a page field must also
  `save_revision()` and (if live) `publish()`, or the admin shows empty/stale content and
  the next publish reverts it.
- **Preview iframe height, three separate bugs:**
  1. *Lazy images* never enter a scaled/offscreen frame's viewport, so the frame loads
     before them and measures too short → strip `loading="lazy"` server-side.
  2. The iframe *element* kept the browser default **150px** height and clipped everything
     below it → set `frame.style.height` to the content height before scaling.
  3. `documentElement.scrollHeight` is inflated by decorative/absolute elements overflowing
     `<html>` (e.g. 1597 vs 1087 real) → measure `body.scrollHeight` for sections.
  4. Header/footer frames: measuring `body.firstElementChild` hit the built-in headers'
     leading `<link>` (height 0) and fell back to the 150px default — a gap under the
     header. `chromeHeight()` takes the bottom of the visible, in-flow children (skipping
     `link`/`style`/`script` and absolute/fixed elements such as a mobile-menu panel).
- **Wagtail's preview uses a fake request** with the Site record's hostname / port
  (`make_preview_request`), not the browser's address. Anything built with
  `request.build_absolute_uri` (we did for the site's CSS / JS) points at the wrong server
  there → link static files root-relative (`previews.asset_urls`).
- **Blocks are identified by class, not name** — sites reuse one block under several names
  (HomePage `hero_section_home`, Builder page `hero1`); keying demo content and the Block
  library by name gave different demos, empty snippets, missing thumbnails and duplicates.
- **Third-party blocks validate things we can't see** (wagtail-link-block's hidden
  `custom_url` has a URL validator) → synthesised demo values go through the block's own
  `clean()` and failing fields are emptied; otherwise the page silently fails to save on a
  field that block's own JS hides.
- **Placeholder image generation** — a custom Wagtail image model has `width` NOT NULL; set
  `img.width/height/file_size` after `file.save(…, save=False)`.
- **LinkBlock over-fill** — synth filled every destination (page + url + document +
  relative), which fails `LinkBlock.clean()`; fill exactly one (a relative path) + label.
- **Empty block showed "None"** (0.2) — `block.get_default()` for a CharBlock is `None`,
  which a template renders as the text "None". An empty new block must use what
  Wagtail's editor saves for a blank field: `field.to_python("")` → `""`, recursing into
  nested StructBlocks (a nested struct's default is a StructValue full of `None`s).

---

## 6. Settings reference

All optional. With nothing set it enables any model with a `body` StreamField and renders
previews unstyled.

| Setting | Default | Purpose |
|---|---|---|
| `PRBLM_BUILDER_PREVIEW_CSS` | `[]` | Front-end CSS loaded in preview frames (static paths or URLs) |
| `PRBLM_BUILDER_PREVIEW_JS` | `[]` | Front-end JS loaded in preview frames |
| `PRBLM_BUILDER_PREVIEW_BODY_CLASS` | `""` | Class on the preview `<body>` |
| `PRBLM_BUILDER_HEADER_TEMPLATE` | `""` | Site header template shown atop the canvas; 2.2: or `{name: template}` for several |
| `PRBLM_BUILDER_FOOTER_TEMPLATE` | `""` | Site footer template shown below the canvas; 2.2: or several by name |
| `PRBLM_BUILDER_FIELD_NAMES` | `("body",)` | StreamField name(s) to build, priority order |
| `PRBLM_BUILDER_PAGE_MODELS` | `None` | `None` = auto-detect; or `["app.Model", …]` |
| `PRBLM_BUILDER_DEMO` | `True` | The admin-only Block library |
| `PRBLM_BUILDER_MENU_LABEL` | `"Prblm Builder"` | Name of the admin sidebar section (2.2; "Page builder" before) |
| `PRBLM_BUILDER_EXCLUDE_TEMPLATE_PREFIXES` | `()` | Block template prefixes to hide |
| `PRBLM_BUILDER_INDEX_SCAN_LIMIT` | `500` | Pages/model scanned for real demo content |
| `PRBLM_BUILDER_EXCLUDE_BLOCKS` | `()` | Hide blocks by name or dotted class path (0.2) |
| `PRBLM_BUILDER_LIBRARY_SCOPE` | `"builder"` | Block library = palette blocks, or `"all"` page types' StreamFields (0.2; page types only 0.9) |
| ~~`PRBLM_BUILDER_SEED_NEW_BLOCKS`~~ | — | Removed in 0.3 (startup warning W001 if still set) |
| `PRBLM_BUILDER_PAGE_TYPE` | `True` | Built-in "Builder page" creatable (0.3, blocks app only) |
| `PRBLM_BUILDER_PAGE_PARENTS` | `[]` | Page types allowed to hold Builder pages (0.4) |
| `PRBLM_BUILDER_PAGE_EXTRA_BLOCKS` | `None` | Site blocks on the Builder page, no migration (0.4) |
| `PRBLM_BUILDER_CANVAS_WIDTH` | `1280` | Desktop width sections render at on the canvas (0.2) |
| `PRBLM_BUILDER_PLACEHOLDER_IMAGES` | `True` | Allow creating placeholder images (0.2; role-shaped, own collection 0.7) |
| `PRBLM_BUILDER_ADMIN_TWEAKS` | `True` | Full-width tab + header link (Wagtail internals) (0.2) |
| `PRBLM_BUILDER_SITE_BLOCK_COLUMNS` | `False` | Two-column forms for the site's own blocks too (0.6; built-ins always) |
| `PRBLM_BUILDER_CANVAS_HEIGHT` | `900` | Viewport height preview frames keep at least, for `vh` sizes (0.7) |
| `PRBLM_BUILDER_PREVIEW_TEMPLATE` | `""` | Site template previews render sections inside (`{{ prblm_section }}`) (0.7) |
| `PRBLM_BUILDER_PREVIEW_SITES` | `{}` | Per-Site overrides (css, js, body_class, body/html_attrs, header/footer_template, template); keys: host:port, host, site name, wildcard (0.7; matching 0.8) |
| `PRBLM_BUILDER_PREVIEW_BODY_ATTRS` | `{}` | Extra `<body>` attributes in the plain preview shell + Builder pages (0.8) |
| `PRBLM_BUILDER_PREVIEW_HTML_ATTRS` | `{}` | Extra `<html>` attributes (0.8) |
| `PRBLM_BUILDER_REDUCE_MOTION` | `True` | Animations / transitions instant under `.prblm-canvas` (0.8) |
| `PRBLM_BUILDER_CANVAS_OVERLAP` | `True` | Transparent header over the first section; negative-margin overlaps (0.9; per site `canvas_overlap`) |
| `PRBLM_BUILDER_BLOCK_ORDER` | `"usage"` | Sidebar + library order: most used first, or `"alpha"` (0.9) |
| `PRBLM_BUILDER_PAGE_CANVAS` | `[]` | Listed page types: without a StreamField → the page canvas; with one → the builder on it (2.1; planned as 2.2) |
| `PRBLM_BUILDER_PREVIEW_FROM_PAGE` | `False` | Previews inside the real rendered page: its head, html/body attrs, StreamField wrapper per block type, body scripts, header/footer (2.1; per site `from_page`) |
| `PRBLM_BUILDER_HEADER_SELECTOR` / `_FOOTER_SELECTOR` | `None` | With the mode: CSS selector of the header/footer in the rendered page; `None` = its top-level `<header>` / last `<footer>`, `""` = none (2.1; per site `header_selector` / `footer_selector`) |

`PRBLM_BUILDER_PREVIEW_CSS` entries may also be `{"template": "fonts.css.html"}` (2.1): a
template rendered with the request and printed inside `<style>`.

Block-level options (not settings): `Meta.builder = False` (hide), `Meta.builder_settings =
[...]` (⚙ panel, 0.5; the section dialog's Settings tab since 2.0), Wagtail's `preview_value` / `description` (0.5). Model attribute:
`builder_layout_panels` (hidden fields the Page tab writes into, 0.5; kept with the builder in 2.0).

A block can also opt out itself: `class Meta: builder = False`.

---

## 7. Known limitations / version coupling

- Some editor-chrome niceties hook into **Wagtail admin internals** and are the most likely
  to need attention on a new Wagtail version (they all degrade gracefully — the feature just
  doesn't activate). All present in Wagtail 8.1:
  - full-width canvas: `.w-form-width`, `.editor-view.side-panel-open` *(admin tweak)*;
  - header "Block library" link: `[data-side-panel-toggle]` *(admin tweak)*;
  - the StreamField's JS object (telepath `wagtail.blocks.StreamBlock`, or
    `#<field>-root.rootBlock`) and its `insert` / `moveBlock` / `deleteBlock` /
    `getState` API, and the form's DOM (`[data-streamfield-child]`, `.w-panel__header`,
    `[data-contentpath]`) *(essential — if missing, Wagtail's own StreamField editor is
    shown)*.
  The two admin tweaks can be turned off with `PRBLM_BUILDER_ADMIN_TWEAKS = False`.
- Built against Wagtail 7 / Django 5.2; 0.1–0.8 required Wagtail 8.1+ / Django 6.1+. Since
  0.9: **Wagtail 7.0+ (<9), Django from Wagtail, Python 3.12+** (CI: Python 3.12–3.15 on the
  latest Wagtail, and Wagtail 7.0 / Django 5.2). Version-dependent imports live in
  `compat.py`; `BuilderSettingsMixin` needs 8.1's `form_layout` (no-op before); block
  `description` / `preview_value` need 6.4. New migrations must depend on
  `wagtailcore.0094` at most (`tests/test_package.py` checks).
- Tests: `prblm_builder/tests/test_builder.py` (generic, shipped — runs in the bundled
  test project or inside a host project via `manage.py test prblm_builder`) and
  `tests/test_*.py` by feature (need the edge-case blocks in `tests/testapp`, so they only
  run in this repo). `python runtests.py` runs both.
- "Not edited yet": exact for sections the plugin filled (recorded hash, 0.7+; per field
  since 2.0); a section without a record counts as unedited while it equals the block's
  default or `preview_value`. Since 1.0, sections 0.6 filled in count as edited.
- The canvas can't reproduce everything a live page does: sections are separate frames,
  so CSS that relies on neighbouring sections (`section + section`) or scripts reading the
  next section, and page-level JS state, look different. Negative-margin overlaps and
  transparent headers are reproduced since 0.9 (the header in its scroll-top state). A preview
  template (`PRBLM_BUILDER_PREVIEW_TEMPLATE`) covers `<body>` attributes and head scripts.
- Auto-save conflicts (`invalid_revision`, e.g. another tab saved first) are Wagtail's to
  report; since 2.0 the builder has no auto-save logic of its own.
- ~~The Layout tab read the published row instead of the latest draft~~ — confirmed and
  fixed in 0.5 (it now works on the latest revision, like Wagtail's editor).

---

## 8. File map

```
prblm_builder/                the installable app (what the wheel ships)
  apps.py            AppConfig.ready() → integration.autoenable()
  integration.py     merge the builder into the StreamField's tab + base_form_class (2.0)
  panels.py          LayoutBuilderPanel (PanelGroup: the canvas + the tab's other panels)
  forms.py           LayoutBuilderForm (records new demo sections + untouched copies)
  registry.py        block/model introspection; block_key; hidden(), previewable(),
                     library scope + origins; swatch_choices
  views.py           builder_context (panel), new_section, preview (GET demo / POST a
                     section's form fields), demo; old builder URLs → redirect
  demo.py            demo content field by field; real-content index (demo fields masked
                     field by field) + usage; placeholders; seeded records; source()
  previews.py        frame (shell or preview template), css/js tags, trim, is_unedited
  pageshell.py       previews from the real rendered page (2.1): render with slots, parse
  pagecanvas.py      the page canvas (2.1): parts, needles, markup
  sites.py           per-site preview settings (PRBLM_BUILDER_PREVIEW_SITES), Preview-as tabs
  compat.py          imports that differ between Wagtail versions (0.9)
  models.py          SeededSection (+ migrations: 0001, 0002 field_hashes)
  chrome.py          header/footer around the canvas (hooks → site template → default)
  mixins.py          BuilderSettingsMixin
  assets.py          installed version for ?v= on static URLs
  settings.py        PRBLM_BUILDER_* readers (all optional)
  wagtail_hooks.py   admin URLs, Prblm Builder menu, form-columns assets
  templates/prblm_builder/  layout_panel.html (the builder), page_canvas.html, demo.html, _sidebar_*.html, _around.html
  static/prblm_builder/     builder.css, library.css (Block library page), builder.js, stream-hook.js, frames.js, fold.js,
                            sidebar.js (hide / show, phones, re-fit; 2.2), page-canvas.js,
                            form-columns.*, vendor/sortable.min.js
  tests/test_builder.py     generic integration tests (shipped)
tests/                        test project (repo only, not shipped)
  settings.py, urls.py      minimal Wagtail settings
  testapp/                  StandardPage (+ opted-out, broken, empty and link blocks),
                            FooterSettings (a non-page StreamField)
  helpers.py                shared test helpers
  test_editor.py, test_canvas.py, test_demo_content.py, test_palette_and_library.py,
  test_previews.py, test_chrome.py, test_options.py (settings), test_form_columns.py,
  test_cleanup.py, test_package.py   by feature (2.0; before: one file per release)
  examples/, test_examples.py the code from docs/EXAMPLES.md
runtests.py                   test runner (also `runtests.py makemigrations`)
.github/workflows/test.yml    CI: Python 3.12–3.15 + Wagtail 7.0 + wheel build check
.github/workflows/release.yml on a v* tag: test, check version, attach wheel + sdist to the release
README.md                     what it is + quick start; user docs in docs/ (0.9 split):
                              GUIDE (features), SETTINGS, TROUBLESHOOTING, UPGRADING, DEVELOPMENT
CHANGELOG.md                  per-release changes
LICENSE                       MIT
docs/plans/               each release's plan + progress log
docs/EXAMPLES.md          copy-paste models / blocks (code mirrored in tests/examples/)
docs/PREVIEWS.md          user guide: make previews match your site (0.8)

prblm_builder/blocks/         optional built-in blocks app (0.3)
  __init__.py        builder_blocks()
  apps.py, checks.py app config; requires wagtail.contrib.settings
  sections/          base.py (shared blocks) + site, heroes, content, conversion, media, utility
  models.py          ThemeSettings, SiteHeader, SiteFooter, BuilderPage (+ migrations 0001–0003)
  theme.py, chrome.py, icons.py
  templatetags/prblm_blocks.py   prblm_assets, prblm_header/footer, pbk_icon/image/placeholder
  templates/prblm_builder/blocks/  section.html base, _link/_heading partials, one per block,
                                   builder_page.html
  static/prblm_builder/blocks/     blocks.css, blocks.js, link-block.js
  wagtail_hooks.py   menu items, hide from Settings, prblm_builder_chrome provider
tests/test_blocks_foundation.py, test_blocks.py, test_builder_page.py
```

**Checking the look.** Tests can't see layout, so CSS was checked by rendering every
block's default content into one HTML file and screenshotting it with headless Chrome at
1280px and 390px (`google-chrome --headless=new --screenshot … --window-size=1280,7600`).

---

## 9. Roadmap / next steps

1. ~~**Demo project + CI**~~ — done in v0.1.0 (`tests/`, `runtests.py`, GitHub Actions).
2. ~~**LICENSE**~~ — MIT, v0.1.0.
3. ~~**Version-proof the admin-chrome features**~~ — `PRBLM_BUILDER_ADMIN_TWEAKS` (0.2);
   console warnings for the cosmetic tweaks; 2.0: if the StreamField's JS object can't be
   found, Wagtail's own StreamField editor is shown instead (nothing can be lost).
4. ~~**HTTP-level test** for saving~~ — done (`tests/test_editor.py` posts the real edit
   form).
5. **Optional default-content editor** — an admin UI to override each block's demo/default
   content (synthesis stays the fallback). Scoped again for 0.7 ("Use as demo content" on a
   real section) and deferred by choice.
6. **Publish to PyPI** so other projects `pip install prblm-builder`. (0.8: the release
   workflow attaches the wheel to each GitHub release, which covers servers without
   GitHub access; PyPI would make the package public — the owner's call.)
7. ~~**Install into another Wagtail project**~~ — done after 0.1.0; led to the 0.2 changes
   (and the draft-vs-live question was settled in 0.5: it works on the latest revision).
8. ~~**Optional built-in blocks**~~ — done in 0.3 (21 blocks, Theme, Header & footer,
   Builder page). Possible next: more blocks (contact form needs storage + spam
   protection), a theme preview on the Theme page, dark-mode aware defaults.
9. **Single-frame canvas** — render the whole page in one frame (sections as positioned
   regions) so CSS / scripts that read neighbouring sections (`section + section`, a wave
   coloured by the next section) work too. Big rewrite; noted in 0.9, not planned.
10. ~~**Dark mode**~~ — done in 2.0: the builder takes its colours from Wagtail's theme
    variables; the Block library (not an admin page) gets the user's Wagtail theme classes
    and its own light / dark values (`library.css`). Previews keep the site's look.
11. **Wagtail 9** — the requirement is `wagtail>=7.0,<9`. Wagtail 9 wasn't released when
    0.11 was made (8.1.1 latest, Dec 2026); when it is, run CI on it, check the admin-class
    tweaks (§7) and the deprecations (`RemovedInWagtail90Warning`), then raise the cap.
12. ~~**One editor (Content + Layout)**~~ — done in 2.0, as the only editor (no setting to
    bring back two tabs: keeping both would have kept all of the sync code). Sections are
    edited in a centred dialog over the page (movable and resizable, so the canvas can stay
    visible while typing). Plan and decisions: `docs/plans/v2.0.0.md`.
13. **Device widths on the canvas** — 1.x had code for tablet / mobile widths but no
    visible buttons for it (dead in the Layout tab); removed in 2.0. Could come back as a
    visible toggle if wanted.
14. ~~**Page canvas (optional)**~~ — done in 2.1.0 (planned as 2.2): listed page types
    without a StreamField. Plan and decisions: `docs/plans/v2.1.0-page-canvas.md`.
