# Upgrading

1. Change the version you install (e.g. `@v2.1.0` → `@v2.2.0` in `requirements.txt`, or
   download the new release wheel) and install it.
2. Run `python manage.py migrate` (and `collectstatic` in production).
3. Restart the server. The plugin's CSS/JS are version-stamped, so browsers load the new
   files without a hard refresh.

If pip says the version is *already installed* (you installed the same version from a
wheel or a branch before), add `--force-reinstall --no-deps` — `--no-deps` keeps pip from
reinstalling Wagtail and Django too.

## Versions and compatibility

From **1.0** the version number says what an upgrade can do (semantic versioning):

- **2.x.y** (patch) — fixes only.
- **2.x** (minor) — new features, always optional or backwards-compatible. Upgrading
  within 2.x never needs changes in your code, settings or templates.
- **3.0** (major) — the only place anything below is removed or changed incompatibly.

2.0 kept everything 1.x promised (below); what it changed is the editor itself — see
**1.x → 2.0** under [Notes per version](#notes-per-version).

**Kept stable through all of 2.x:**

- **Settings** — every `PRBLM_BUILDER_*` setting in [SETTINGS.md](SETTINGS.md), with its
  meaning and default.
- **Hooks** — `prblm_builder_chrome`, `prblm_builder_chrome_for_page` (and its
  `prblm_builder.chrome.Shared` return value, since 2.0.1),
  `prblm_builder_page_options`, `prblm_builder_swatch_colors`,
  `register_prblm_builder_menu_item`, with their arguments.
- **Python API** — `prblm_builder.panels.LayoutBuilderPanel`,
  `prblm_builder.forms.LayoutBuilderForm`, `prblm_builder.mixins.BuilderSettingsMixin`,
  `prblm_builder.blocks.builder_blocks()`; block options `Meta.builder = False`,
  `Meta.builder_settings`, `builder_layout_panels` on page models; the
  `manage.py prblm_builder_cleanup` command.
- **Templates and previews** — the template tags (`{% prblm_static %}`, `{% prblm_assets %}`,
  `{% prblm_header %}` / `{% prblm_footer %}`, `{% pbk_icon %}`, `{% pbk_image %}`), the
  `prblm_preview` template variable, `request.is_prblm_preview`, and the `prblm-canvas`
  class on preview `<html>`.
- **Built-in blocks** — block names, field names and class paths
  (`prblm_builder.blocks.sections.*`): they're in your pages' data and migrations, so they
  are only ever added to, never renamed or removed (also not in 2.0 without a migration
  path). Their look may be refined in a minor version.
- **Supported versions** — Wagtail 7.0 up to (not including) 9, and Python 3.12+, for all
  of 2.x. Support for a new Wagtail major is added in a minor release.

**Not covered** (may change in any release): anything whose name starts with `_`, the
modules' other functions, the builder's HTML, CSS and JavaScript, the admin URLs under
`/admin/page-builder/`, and how demo content is chosen in detail.

**Deprecations.** If something above has to be renamed or replaced in 2.x, the old name
keeps working until 3.0 and Django's system checks (`manage.py check`, also on start-up)
warn about it with the replacement — so you can move over at your own pace. Each one is
listed in the CHANGELOG and below.

## Notes per version

What changed in each version: [CHANGELOG.md](../CHANGELOG.md).

**2.1 → 2.2** — run `python manage.py migrate` if you use the built-in blocks app
(`prblm_builder.blocks`; migration `0004_header_footer_designs` records the new Design
field and adds empty "site template" fields — no data changes); no setting needs changing.
- Built-in **Header** and **Footer** have designs now (Header: Classic / Centred /
  Minimal, Footer: Columns / Simple / Centred). Existing ones stay Classic / Columns and
  look the same. Adding a Header / Footer starts with a gallery of the designs.
- `PRBLM_BUILDER_HEADER_TEMPLATE` / `_FOOTER_TEMPLATE` also accept several templates by
  name; a single path works as before. Builder pages that chose "My site's own" keep it.
- The admin sidebar section **Page builder** is now called **Prblm Builder**. To keep the
  old name: `PRBLM_BUILDER_MENU_LABEL = "Page builder"`. Admin addresses don't change.
- The **Wider preview** button (bottom right of the canvas) is replaced by a **‹ Hide**
  button next to the sidebar's tabs; a round button at the canvas's top left brings the
  sidebar back, and the browser remembers it. Tell your editors.
- With `PRBLM_BUILDER_PREVIEW_FROM_PAGE`, the canvas now also shows what your page
  template renders **above and below** the sections (a title, an intro), read-only. If
  something shows there that shouldn't (e.g. a site header that isn't a top-level
  `<header>`), point `PRBLM_BUILDER_HEADER_SELECTOR` / `_FOOTER_SELECTOR` at it.
- The editor has a phone layout below 800px wide.

**2.0 → 2.1** — nothing to do: no migrations, no setting changes; install and restart.
- New, optional: `PRBLM_BUILDER_PREVIEW_FROM_PAGE = True` makes previews take the fonts, CSS,
  scripts, page column, header and footer from your real page — you can then drop
  `PRBLM_BUILDER_PREVIEW_CSS` / `_JS` / `_BODY_CLASS` and the header/footer template
  settings (header/footer templates you keep still win). Check the Block library and a page
  or two afterwards. Also new: `{"template": …}` entries in `PRBLM_BUILDER_PREVIEW_CSS`.
- The Block library lists blocks that share a name on different page types separately
  (labelled with their class) and says where each can be added; its card addresses changed
  (not covered by the promise above).
- Page types **without** the builder now show a short note at the top of their editor.
- Install from the public repository with HTTPS — no SSH key or token needed any more.
- New, optional: `PRBLM_BUILDER_PAGE_CANVAS = ["app.Model", …]` — page types without a
  StreamField show the whole page in their first tab (click a part to edit it); listed
  page types with a StreamField get the builder on it. Unlisted page types don't change.

**2.0.0 → 2.0.1** — nothing to do. Optional: if a `prblm_builder_chrome_for_page` hook
of yours returns the site's shared header/footer, wrap it in
`prblm_builder.chrome.Shared(html, template=…)` so the Page tab says so.

**1.x → 2.0**

- Run `python manage.py migrate`: one small migration (the demo-content records gain a
  fingerprint per field). Then restart.
- **One editor instead of two tabs.** The builder is now the page editor's **Content** tab
  (the tab that held your StreamField, which becomes the first tab). There's no Layout tab
  any more, and nothing to keep in sync: a section's words and images are edited from the
  canvas (✎, double-click or right-click → Edit…), in a dialog over the page, and the
  canvas updates as you type. The page's other Content fields (its title, an intro…) are in the sidebar's
  **Page** tab. Tell your editors; nothing else changes for them — Save draft / Publish work
  as before, now also on Wagtail 7.0 without saving first.
- **Section settings** (`Meta.builder_settings`) are on a **Settings** tab in the section
  dialog instead of a ⚙ popover. Same fields, nothing to change in your blocks.
- **Two columns for every block** in the section dialog — your own blocks too, without
  `PRBLM_BUILDER_SITE_BLOCK_COLUMNS` (which still works for the rest of the admin).
- **Wagtail 8.1 auto-save** now saves the builder's changes as you make them (in 1.x the
  Layout tab's changes waited for your Save). To keep changes only on Save draft /
  Publish, set `WAGTAIL_AUTOSAVE_INTERVAL = 0`.
- **No code changes needed.** If you put `LayoutBuilderPanel()` in a "Layout" tab yourself
  (1.x style), 2.0 merges it into the tab with your StreamField, keeping any other panels
  that tab had. To place the builder yourself in 2.x, give it the panels it should hold —
  the StreamField's panel becomes the canvas, the others go to the sidebar's Page tab:

  ```python
  edit_handler = TabbedInterface([
      ObjectList([LayoutBuilderPanel([FieldPanel("title"), FieldPanel("body")])],
                 heading="Content"),
      ObjectList(Page.promote_panels, heading="Promote"),
  ])
  ```
- **Gone:** the "Save draft now" banner and "Untitled page N" title on new pages (new pages
  are built directly), the bar "Layout changes can't be saved on this Wagtail version"
  (if the builder can't connect to a future Wagtail it shows Wagtail's own StreamField
  editor instead), and the `check-setting/` admin URL. If your own CSS or JavaScript
  targeted the builder's HTML (not covered by the promise above), check it.
- **Block library:** each card says where its example comes from. Demo sections that were
  partly edited before 2.0 still count as edited as a whole; from 2.0 on, only the fields
  someone changed are borrowed.

**0.11 → 1.0**
- No migrations, no setting changes — install and restart.
- 1.0 marks the plugin stable: see [Versions and compatibility](#versions-and-compatibility)
  for what 1.x keeps working.
- Sections filled in by 0.6 or older (before demo-content records existed, 0.7) now count
  as edited: they no longer show "Not edited yet". Sections added in the Content tab that
  still hold the block's default or `preview_value` are still marked.
- If the editor can't find Wagtail's page edit form (a future Wagtail changing its HTML),
  the Layout tab shows a red bar instead of losing layout changes silently.
- Python 3.15 is supported.


**0.10 → 0.11**
- No migrations, no setting changes — install and restart.
- New sections are validated on Save / Publish: a block the plugin can't fill in (marked
  "Needs your content before publishing" in the sidebar) gives a form error naming the
  section instead of being saved invalid.
- Demo content keeps fields that `preview_value` or real content leave empty; check the
  Block library once — some previews show less placeholder text now.
- Workarounds you can drop: a `PRBLM_BUILDER_PAGE_MODELS` list added only to stop child
  page types losing their fields; a `preview_value` added only to stop optional fields
  being filled.

**0.9 → 0.10**
- No migrations, no setting changes — install and restart (hard-refresh the editor once).
- After Save draft / Publish the editor reopens the tab you saved from (it used to always
  open Layout).
- Publishing an "Untitled page N" asks in the editor instead of the browser's confirm box.
- Selected sections also show their padding (green), next to their margins (orange).
- Changes made in the Content tab (added, deleted, moved or edited sections) now show in
  the Layout tab — after Wagtail's auto-save, or on Wagtail 7.0 after you save.
- Demo content picks up newly published content at once, and is no longer re-read every
  minute while nothing changes.

**0.9.0 → 0.9.1**
- No migrations, no setting changes — install and restart.
- Optional: `python manage.py prblm_builder_cleanup` removes demo-content records left
  behind by pages deleted before 0.9.1 (`--dry-run` first to see how many).

**0.8 → 0.9**
- Run `python manage.py migrate` as usual (nothing new to apply; one migration's
  dependency was lowered so it also works on Wagtail 7.0 — safe for sites that already ran it).
- The package now only requires Wagtail (7.0+, below 9). If you installed 0.8 with
  `--no-deps` on an older Wagtail and patched it by hand, reinstall normally and drop the
  patches — they're included.
- The canvas now overlaps a transparent header and sections with negative margins like
  the live page. Prefer them stacked? `PRBLM_BUILDER_CANVAS_OVERLAP = False`.
- The Layout sidebar and Block library list the most used blocks first.
  `PRBLM_BUILDER_BLOCK_ORDER = "alpha"` keeps A–Z.
- The Block library's site chooser is now the **Preview as** tabs and only appears with
  more than one Wagtail Site.
- `PRBLM_BUILDER_LIBRARY_SCOPE = "all"` no longer lists blocks of snippets, settings and
  menu apps — only page types.
- The full-screen builder at `/admin/page-builder/page/<id>/` (unlinked since 0.2) is gone:
  that address opens the page editor, and its separate save endpoint was removed — pages
  are saved only through Wagtail's Save draft / Publish.
- Preview requests have `request.is_prblm_preview = True`; see
  [Keep analytics out of previews](https://github.com/prblmcodes/prblm-builder/blob/main/docs/PREVIEWS.md#keep-analytics-and-seo-tags-out-of-previews).

**0.7 → 0.8**
- No migrations, no required changes — install the new version and restart.
- Previews now have `class="prblm-canvas"` on `<html>`, and animations / transitions run
  instantly in them (`PRBLM_BUILDER_REDUCE_MOTION = False` to keep them).
- Gaps between sections on the canvas now merge like on a page (they used to add up), so
  sections may sit closer together than in 0.7 — that's the live spacing.
- `PRBLM_BUILDER_PREVIEW_SITES` keys may now be site names or wildcards; exact hostnames
  keep working.
- If you override `builder_page.html`, add `{% prblm_site_html_attrs %}` to `<html>` and
  `{% prblm_site_body_attrs %}` to `<body>` to get the new attribute settings there.

**0.6 → 0.7**
- Run `python manage.py migrate` — the plugin now has one small table (`SeededSection`) to
  remember which sections hold its own demo content.
- New sections get **neutral** demo text ("Section heading", "Button label") instead of
  sample marketing copy, and images that fit each field. Sections already saved keep their
  content; ones 0.6 seeded and nobody edited are still recognised as "Not edited yet".
- Demo content is only borrowed from **published** pages now (not drafts), and never from
  untouched demo sections.
- A "Builder placeholders" image collection may appear (placeholders shaped for banners,
  logos and photos, created only when no library image fits). Turn it off with
  `PRBLM_BUILDER_PLACEHOLDER_IMAGES = False`.
- Builder pages wrap the header in `<div class="prblm-header-slot">` and pad `<main>` by a
  fixed header's height. If you override `builder_page.html`, copy that part.
- Two-column forms switch to one column below 720px of form width (was 560px).
- Optional new settings: `PRBLM_BUILDER_CANVAS_HEIGHT`, `PRBLM_BUILDER_PREVIEW_TEMPLATE`,
  `PRBLM_BUILDER_PREVIEW_SITES`; dict entries in `PRBLM_BUILDER_PREVIEW_CSS` / `_JS`.

**0.5 → 0.6**
- No migrations, no setting changes needed — just install the new version (with
  `--force-reinstall` if you tested a 0.6.0 wheel or branch before) and restart.
- The **Layout** tab is now the first tab in the page editor.
- The built-in blocks' forms use two columns. Want it for your own blocks too?
  `PRBLM_BUILDER_SITE_BLOCK_COLUMNS = True`.
- Builder pages that show your site's header/footer, or contain your own blocks, now load
  your site's CSS/JS (`PRBLM_BUILDER_PREVIEW_CSS` / `_JS`) — so make sure those are set.
- Built-in blocks are now shielded from your site's global CSS. If you relied on a site rule
  changing a built-in block (other than fonts, which they still inherit), use the Theme or
  your own block instead.
- Your blocks in `PRBLM_BUILDER_PAGE_EXTRA_BLOCKS` no longer need the same names as on your
  other page types to share demo content.

**0.4 → 0.5**
- Run `python manage.py migrate` (migration `0003_link_types` only updates the built-in
  blocks' stored definitions — no content changes).
- If you use `builder_blocks()` in your own page models, run `python manage.py
  makemigrations` once: it records the new link fields as an "Alter field" (no data change).
- Existing links keep working: their link type is worked out from what they contain.
- Builder pages: the header/footer choice moved from the Content tab to the Layout
  sidebar's **Page** tab.
- Sections added with 0.4's example content may lose their "Not edited yet" badge (the
  example links changed shape). Nothing else changes.

**0.3 → 0.4**
- Run `python manage.py migrate`. Your 0.3 **Header & footer** content moves
  automatically into **Prblm Builder → Headers / Footers**, marked as the site default.
- `{% prblm_header %}` / `{% prblm_footer %}` keep working (they show the site default).
- Builder pages get *Header* / *Footer* options; existing ones use **Site default**, so
  nothing changes on your site.
- New optional settings: `PRBLM_BUILDER_PAGE_PARENTS`, `PRBLM_BUILDER_PAGE_EXTRA_BLOCKS`.

**0.2 → 0.3**
- `PRBLM_BUILDER_SEED_NEW_BLOCKS` was removed: new blocks always start with content and
  the canvas marks them **"Not edited yet"**. Delete the setting (a startup warning,
  `prblm_builder.W001`, reminds you).
- The Block library moved from *Settings* to the new **Page builder** sidebar section (called **Prblm Builder** since 2.2).
- The built-in blocks are new and optional — nothing changes unless you add
  `prblm_builder.blocks`.
