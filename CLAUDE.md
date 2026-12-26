# prblm-builder — project context for Claude

This repo is a standalone **Wagtail page-builder plugin**, extracted from a host Wagtail
site ("bemore") where it was first developed. The goal now is to make it cleanly
installable in **any** Wagtail project.

**Read `docs/DEVELOPMENT_HISTORY.md` first** — it has the full architecture, every design
decision, the bugs that shaped the code, the settings reference, and the roadmap. This
file is just the quick orientation.

## What it does
Turns the Wagtail page editor's **Content** tab into a builder: drag the site's own
StreamField blocks onto a canvas, and edit a section's fields in a dialog over the page
while the canvas updates live. It discovers blocks by introspection and auto-attaches to every
block-based page model (from `apps.ready()`). Since 2.0 there is **one editor**: the canvas
**drives Wagtail's own StreamField JavaScript** (insert / moveBlock / deleteBlock), the
section editor *is* Wagtail's StreamField form shown one section at a time, and the page
saves exactly as Wagtail saves it. Ships a Block library (demo page) with demo content
chosen field by field (preview_value → real site content of the same block → default →
neutral generated).

## Where things live
- `prblm_builder/integration.py` + `panels.py` — merges the builder into the tab holding
  the StreamField (made first; the tab's other panels → sidebar "Page" tab; 1.x Layout
  tabs are folded in) + composes the save form.
- `prblm_builder/forms.py` — thin `LayoutBuilderForm`: on save records new demo sections
  (`_pb_seeded`) and untouched copies (`_pb_copies`) as `SeededSection`s ("Not edited yet"
  detection lives in `previews.is_unedited`).
- `prblm_builder/registry.py` — finds models/blocks; palette + Block library lists (one
  library entry per block class, `library_entries`; names can clash across page types);
  page types without the builder (`pages_without_builder`; their editor gets a note via
  `integration.note_model`); hiding rules (`Meta: builder = False`, `PRBLM_BUILDER_EXCLUDE_BLOCKS`).
- `prblm_builder/demo.py` — demo content, field by field (preview_value → real → default → generated, then `clean()`); `models.py` `SeededSection` records the plugin's own demo sections; `cleanup.py` removes a deleted page's records (pre_delete → on_commit) and backs `manage.py prblm_builder_cleanup`.
- `prblm_builder/previews.py` — iframe frame (+ preview template, asset tags), trimming, "Not edited yet"; `sites.py` — per-site preview settings; `pageshell.py` — opt-in previews from the real rendered page (`PRBLM_BUILDER_PREVIEW_FROM_PAGE`, 2.1: renders the page with a slot per block type, takes head / attrs / wrapper / header / footer; cached; failure → preview settings + a note).
- `prblm_builder/views.py` — `builder_context` (the panel's context + `pb-config` JSON) / `new_section` (Wagtail form state for a new or pasted section) / preview (GET demo, POST one section's current form fields) / demo; the old builder URLs redirect to the editor. Pages are saved only through Wagtail's edit form.
- `prblm_builder/static/prblm_builder/builder.{js,css}` — the canvas, in the editor page itself (no outer iframe; CSS scoped to `.pb-root`): drives the StreamField, section previews via POST → `srcdoc`, the section dialog (Content / Settings tabs), undo/redo (layout snapshots + one step per field), overlap; `stream-hook.js` — finds the StreamField's JS object on every Wagtail (hooks telepath; `rootBlock` on 8.1); `frames.js` — measuring preview frames: margins, negative-margin overlaps, transparent headers (shared with the Block library); `fold.js` — foldable groups.
- `prblm_builder/static/prblm_builder/library.css` — the Block library page's layout + light/dark colours (it's not an admin page and has no `.pb-root`; `views._theme_class` gives it the user's Wagtail theme classes). builder.css takes its colours from Wagtail's `--w-color-*` variables, so it follows the admin theme; previews keep the site's look.
- `prblm_builder/static/prblm_builder/form-columns.{js,css}` — two-column block forms
  (CSS does the layout; JS only marks unpaired fields; built-ins = `pbk-form` class, site
  blocks via `PRBLM_BUILDER_SITE_BLOCK_COLUMNS` + `form-columns-site.css`; every block in
  the builder's section dialog via the `.pb-edit` rules).
- `prblm_builder/pagecanvas.py` + `panels.PageCanvasPanel` + `templates/prblm_builder/page_canvas.html` + `static/prblm_builder/page-canvas.js` — the page canvas (`PRBLM_BUILDER_PAGE_CANVAS`, 2.1): listed page types **without** a StreamField show the whole page (rendered from the unsaved form by `views.page_canvas`); fields found by value (`markup`) or `{% prblm_field %}`; click → the panel moved into the dialog. Listed types **with** a StreamField get the builder on it.
- `prblm_builder/static/prblm_builder/sidebar.js` (2.2) — shared by both editors: the sidebar's "Hide" button / floating show button `.pb-show` (remembered in localStorage `prblm-builder:sidebar`), the phone layout below 800px (sidebar = full-screen sheet opened from the bottom bar `.pb-mbar`; `.pb-phone` / `.pb-sheet-open` on the root), and `prblmOnResize` (re-fit on the canvas area's own size — Wagtail's side panels don't resize the window). Phone CSS in builder.css is scoped to `.pb-root` (library.css has its own).
- Page content around the sections (2.2, `PREVIEW_FROM_PAGE` only): `pageshell._content_around` → `Shell.above` / `.below` (without header / footer / scripts); `views.page_around` renders them from the unsaved form (sections dropped from the POST); builder.js shows them read-only (`.pb-around`), a click opens the Page tab.
- `prblm_builder/chrome.py` — header/footer around the canvas (page hook → template setting → real page with `PREVIEW_FROM_PAGE` → default hook).
- `prblm_builder/mixins.py` — `BuilderSettingsMixin` (section settings → Wagtail's settings area).
- `prblm_builder/settings.py` — one reader per `PRBLM_BUILDER_*` setting (all optional).
  User-facing reference: `docs/SETTINGS.md`; dev table: history doc §6.
- `prblm_builder/blocks/` — **optional** app with the 21 built-in blocks (`sections/`), Theme
  + Headers/Footers (snippets) + Builder page (`models.py`, `fields.py`), `{% prblm_assets %}` etc.
  (`templatetags/prblm_blocks.py`), self-contained `blocks.css`/`blocks.js`. The core must
  never import it; it plugs in via hooks (`register_prblm_builder_menu_item`,
  `prblm_builder_chrome`, `prblm_builder_chrome_for_page`, `prblm_builder_page_options`).
- `tests/` + `runtests.py` — the bundled test project (not shipped); CI in `.github/workflows/`.

## Conventions / gotchas (learned the hard way)
- **Django templates:** never use `{# … #}` for multi-line comments — they render as
  visible text. Use `{% comment %}…{% endcomment %}`.
- **Data migrations** that read soon-to-be-removed fields must use `apps.get_model` (the
  historical model), not `from app.models import …`, or they silently convert nothing. A
  data migration that sets a page field must also `save_revision()` + `publish()`.
- **Preview iframes:** strip `loading="lazy"` server-side; set the iframe's own height; size
  sections from `body.scrollHeight` (not `documentElement.scrollHeight`). Frame views need
  `@xframe_options_sameorigin`.
- Some full-width / header-link / preview-coexist features depend on **Wagtail admin
  classes** and degrade gracefully — they're the first things to check on a new Wagtail
  version (switchable via `PRBLM_BUILDER_ADMIN_TWEAKS`).
- **Adding a setting:** reader in `settings.py`, row in `docs/SETTINGS.md` (and the feature's part of `docs/GUIDE.md`) + history
  doc §6, CHANGELOG entry, a test in `tests/test_options.py`.
- **2.x compatibility promise** (`docs/UPGRADING.md`, "Versions and compatibility"): never
  remove or rename a setting, hook, public class or template tag in 2.x. A renamed setting
  goes in `settings.RENAMED_SETTINGS` (old name keeps working, check W002 warns) until 3.0.
- **Built-in blocks are a promise:** block names, field names and class *module paths*
  (`prblm_builder.blocks.sections.*`) end up in sites' data and migrations — never rename
  or move; only add. Changing a block definition needs
  `python runtests.py makemigrations prblm_builder_blocks` (BuilderPage records them).
- **Migrations:** `makemigrations` makes them depend on the newest wagtailcore migration —
  lower it to `('wagtailcore', '0094_alter_page_locale')` and use
  `getattr(settings, "WAGTAIL_PAGE_MODEL", "wagtailcore.page")`, or Wagtail 7.0 sites can't
  migrate (`tests/test_package.py` checks). Never change an already released migration's
  dependency to something newer.
- **Wagtail quirks:** `ChoiceBlock` ignores `Meta.default` (set it in `__init__`); admin
  menus are built once (use `is_shown()` for setting-dependent items); list items get a
  fresh random `id` on every save, empty text becomes `""` and rich text gains
  `data-block-key` (compare content via `previews._canon`); block **defaults** are part of
  the migration description; Wagtail 8.1 **auto-saves drafts** on form changes (the plugin
  leaves it alone by decision; sites turn it off with `WAGTAIL_AUTOSAVE_INTERVAL = 0`).
- **Always work on the draft:** load pages for the builder with `views._editing_page`
  (latest revision), never the published row.
- **Built-in block CSS:** every rule scoped to `.pbk…`; the shield at the top of
  `blocks.css` (`all:revert`, one class of specificity) must stay *before* the block rules.
  After CSS changes, compare all 21 blocks with/without a hostile site stylesheet.
- **Check both themes and the Block library** after builder CSS changes: Wagtail light + dark (Playwright `color_scheme="dark"`), and the library page, which shares builder.css but isn't inside `.pb-root`.
- **Check CSS / JS in a real browser** — screenshot blocks with headless Chrome, and drive
  admin flows with Playwright (`channel="chrome"`) against a throwaway dev server (see the
  history doc); Django tests can't run the JS or see layout.

## Running / testing
`python runtests.py` runs `prblm_builder/tests/` against the bundled test project in
`tests/` (settings + `tests.testapp.StandardPage` with a `body` StreamField). CI
(`.github/workflows/test.yml`) runs it on Python 3.12–3.15 and checks the wheel builds.
Supported: **Wagtail 7.0+ (<9), Django from Wagtail (5.2+), Python 3.12+**. CI runs the
latest Wagtail and Wagtail 7.0. Version-dependent imports go in `prblm_builder/compat.py`.

## Current state
User docs: `README.md` = what it is + quick start (links are absolute GitHub URLs — it's
also the package page); `docs/GUIDE.md` = every feature in order; `docs/SETTINGS.md`,
`docs/TROUBLESHOOTING.md` (by topic), `docs/UPGRADING.md`, `docs/DEVELOPMENT.md`. Put new
user-facing docs in the matching file, not the README.
Latest release **v2.2.0** (2026-12-27, branch `release-2.2`, merged into `main`; plan `docs/plans/v2.2.0.md`): canvas re-fit, sidebar hide button, page content around the sections, phone layout, "Prblm Builder" menu name (`PRBLM_BUILDER_MENU_LABEL`), Header / Footer designs (built-in only: `Meta.prblm_designs` → `registry.designs`; gallery on add, `blocks/wagtail_hooks.DesignCreateView`; migration blocks 0004), the site's own header / footer templates by name (`chrome.templates` / `is_registered`, `SiteHeader.site_template`, Builder page `*_site_template`), a live preview on the Header / Footer form (`blocks/panels.ChromePreviewPanel`, `blocks/views.chrome_preview`, `chrome-preview.js`).
Before that **v2.1.0** (2026-12-17, branch `release-2.1`, merged into `main`): previews from the real page, Block library fixes, and the page canvas planned as "2.2" — released together as 2.1.0 (plans `docs/plans/v2.1.0.md`, `docs/plans/v2.1.0-page-canvas.md`). 2.0 = one editor. Earlier plans in `docs/plans/`. Preview setup guide for users: `docs/PREVIEWS.md`. Pushing a `v*` tag attaches the wheel to the GitHub release (`.github/workflows/release.yml`). Copy-paste usage examples:
`docs/EXAMPLES.md` — its code lives in `tests/examples/` (keep them identical). Install in another project
with `pip install "prblm-builder @ git+https://github.com/prblmcodes/prblm-builder.git@<tag or branch>"` (the repo is public).
Tests: `prblm_builder/tests/` (generic, shipped) + `tests/test_options.py` (needs the
edge-case blocks in `tests/testapp`).
Remaining roadmap in the history doc §9.

## Note on the raw transcript
`.history/` (gitignored) may hold the raw build-session transcript from the host project.
It's large and contains host-site infra details — **keep it out of git and don't share it.**
Use `docs/DEVELOPMENT_HISTORY.md` as the shareable record.
