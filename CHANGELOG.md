# Changelog

## 2.2.0 — 2026-12-27

From testing 2.1 in the editor: the canvas keeps its fit when Wagtail's panels open and
close, the sidebar can be hidden, mixed pages show their own content, and the editor
works on phones. The built-in Header and Footer come in several designs, have a live
preview on their form, and can be your site's own header / footer templates. With the
built-in blocks app, run `migrate` (one migration, no data changes); no setting needs
changing — see
[2.1 → 2.2](docs/UPGRADING.md#notes-per-version).

**Added**
- **Header and Footer designs** (built-in blocks): the Header comes as **Classic**
  (today's), **Centred** and **Minimal**, the Footer as **Columns** (today's), **Simple**
  and **Centred** — the same content laid out differently, so switching keeps it (the
  block's new **Design** field). Adding a Header / Footer (Prblm Builder → Headers /
  Footers) starts with a gallery of the designs. The builder's list and the Block library
  show each design as its own entry ("Header — Centred"). Existing Headers / Footers stay
  Classic / Columns. Migration `prblm_builder_blocks.0004` (block definitions only).
- **Live preview on the Header / Footer form**: the header / footer as the site shows it,
  updated as you type, at Desktop / Tablet / Phone width, kept in view while you scroll;
  click a text in it to jump to its field.
- **Your site's own headers / footers, several and as Headers / Footers**:
  `PRBLM_BUILDER_HEADER_TEMPLATE` / `_FOOTER_TEMPLATE` also take several templates by
  name (`{"Main": "…", "Campaign": "…"}`; a single path still works, also per site). The
  Add gallery has a **Your site's header** card for each: such a Header shows the
  template (no content fields — it's edited in code) and can be the site default or
  chosen by name. Builder pages list each template in their Header / Footer dropdown
  (pages that chose "My site's own" before keep the first). With several, the canvas of
  your own page types shows the one the site-default Header shows, else the first.
  New fields `site_template` (Headers / Footers) and `header_site_template` /
  `footer_site_template` (Builder pages), in the same migration `0004`.
- **Phones and small tablets** (below 800px wide): the canvas takes the whole width (the
  page at desktop size, scaled down; pinch to zoom). The sidebar opens as a full-screen
  sheet from a bottom bar (**Add section**, **Page**; on the page canvas **All page
  fields**) or the round button at the canvas's top left. A block tapped in the sheet is added below the
  selected section. Tap a section to select it (its buttons — move up / down, edit,
  duplicate, remove — are in the bottom bar), tap it again to edit it; the section dialog
  is full screen and fits the screen's width. No dragging on phones. The Block library
  stacks its list above the cards and starts on **Mobile**; **Desktop** and **Tablet**
  show those layouts scaled down to the phone's width.
- **The page's own content around the sections**, with `PRBLM_BUILDER_PREVIEW_FROM_PAGE`:
  what a page's template shows above and below its StreamField (a title, an intro…) is on
  the canvas, rendered from the unsaved form so it follows the Page tab while you type.
  It's read-only there: hover says "Page fields · edit in the Page tab", a click opens the
  Page tab. The site's header and footer aren't part of it.
- **Hide the sidebar** with the small **‹ Hide** button next to its tabs, in the builder
  and on the page canvas: it slides away and the canvas takes the whole width; a round
  button floating at the canvas's top left brings it back. The browser remembers the
  choice.

**Changed**
- The plugin's admin sidebar section is called **Prblm Builder** (was **Page builder**),
  also above the Block library's title. New setting `PRBLM_BUILDER_MENU_LABEL` names it
  differently (e.g. `"Page builder"` to keep the old name). The app's name in Wagtail's
  group permissions is "Prblm Builder" too. Addresses (`/admin/page-builder/…`) are
  unchanged.
- The bottom-right **Wider preview** button is gone: the sidebar's **Hide** button does
  the same.
- Wagtail's comment **+** buttons in the sidebar and the section dialog sit at the end of
  each field's label row (inside the title field) instead of beside the field, so the
  fields use the whole width.

**Fixed**
- The canvas didn't re-fit when its area changed size without the window changing:
  opening or closing Wagtail's preview or comments panel, its side menu. Previews stayed
  at the old size until a reload; they now follow the canvas's own width.
- On the page canvas, the Title field in the dialog had Wagtail's big headline style.
- The Page tab's fields were narrower than the sidebar (space kept for the comment
  buttons), so the highlight after clicking the page's content looked off-centre.

## 2.1.0 — 2026-12-17

From a site tested with settings only (no template changes): previews can now come from
the real page, the Block library tells blocks and page types apart, and pages without
sections can be edited on a canvas too. No migrations, no setting changes needed — see
[2.0 → 2.1](docs/UPGRADING.md#notes-per-version).

**Added**
- **The page canvas** (opt-in): `PRBLM_BUILDER_PAGE_CANVAS = ["events.EventPage", …]`. A
  listed page type **without** a StreamField shows the whole page in its first tab,
  rendered from the unsaved form and updated as you type. Hover a part to see which field
  it shows; click it to edit that field (with the rest of its panel group) in a dialog.
  Every field is also in the sidebar's Page list (inline lists only there). Fields are found
  by their value in the page — no template changes; `{% prblm_field page "name" %}…
  {% endprblm_field %}` (`prblm_builder_tags`) marks a place exactly where needed. Links
  and forms don't act on the canvas; if the page can't be rendered, the tab shows
  Wagtail's normal form with a note. A listed page type **with** a StreamField gets the
  builder on it even if the field isn't named in `PRBLM_BUILDER_FIELD_NAMES`.
- **Previews from the real page** (opt-in): `PRBLM_BUILDER_PREVIEW_FROM_PAGE = True` (per
  site: `"from_page"`). Previews take the `<head>` (stylesheets, inline styles and fonts,
  scripts), the `<html>` / `<body>` attributes, the elements around the StreamField (per
  block type), the scripts at the end of `<body>` and the header and footer from the page
  rendered as Wagtail's preview renders it — so fonts inlined in `base.html`, a page
  template's column around prose sections, and headers / footers written into
  `base.html` all show on the canvas, with no template changes. The editor uses the page
  being edited (its latest draft); new pages and the Block library the newest published
  page of the type. If the page can't be rendered, previews use the preview settings and
  the builder's sidebar and the Block library say why.
- `PRBLM_BUILDER_HEADER_SELECTOR` / `_FOOTER_SELECTOR` (per site `"header_selector"` /
  `"footer_selector"`): where the header / footer are in the rendered page (default: its
  top-level `<header>` / `<footer>`; `""` = none). A `prblm_builder_chrome_for_page` hook
  and `PRBLM_BUILDER_HEADER_TEMPLATE` / `_FOOTER_TEMPLATE` still win.
- `PRBLM_BUILDER_PREVIEW_CSS` entries can be `{"template": "fonts.css.html"}`: a template
  of CSS (e.g. `@font-face` rules using `{% static %}`) rendered into a `<style>`.
- **Block library:** each card says which page types it **can be added on**, with a page-type
  filter; page types **without the builder** are listed with the reason; a note when a real
  page loads other stylesheets than `PRBLM_BUILDER_PREVIEW_CSS` (without the real-page mode).
- Page types without the builder say so at the top of their editor ("This page type has no
  sections, so it uses Wagtail's normal form", with the reason for developers).

**Fixed**
- Wide fields (Wagtail's date fields) ran past the edge of the builder sidebar's Page tab.
- Two different blocks with the same name on different page types (e.g. `hero_section` on
  the home page and on a project index) showed as one card in the Block library, the other
  one never shown. Now each block has its own card, labelled with its class
  ("Hero section (InnerPageHeroBlock)"), previewed on its own page type.

**Docs**
- The repository is public: install with a plain HTTPS URL, no SSH key or token.
- New guide parts: sites whose header, footer or fonts live inside `base.html`; previews
  from the real page; blocks with the same name. The quick start says which routes need
  template changes (only the preview template).

## 2.0.1 — 2026-12-15

Fixes from the first site upgraded to 2.0.

**Fixed**
- Empty choosers (page, document, video…) in the section dialog and built-in blocks' forms
  showed the chosen-item row stacked over the **Choose…** button (2.0.0's image-field
  layout overrode Wagtail hiding it). They show only the button again.
- Folded panels in the builder's **Page** tab couldn't be opened: Wagtail draws the fold
  arrow left of the panel, where the sidebar cut it off. The arrow now sits at the start of
  the panel's heading; clicking it or the heading folds and unfolds.
- Page tab fields stuck out past the sidebar on pages with comments (Wagtail's comment
  button sits right of each field): the tab leaves room for it.
- The bundled test `test_preview_demo_and_unsaved_section` skips on sites whose
  `rich_text` block isn't a plain `RichTextBlock` instead of failing.

**Changed**
- The Page tab's note for a header/footer that a `prblm_builder_chrome_for_page` hook
  gives no longer claims it's "built into the page, not shared": it says the page type sets
  it in code. A hook returning the site's **shared** header/footer can now say so — return
  `prblm_builder.chrome.Shared(html, template="includes/header.html")` and the note calls it
  the site's shared header, naming the template for developers.

## 2.0.0 — 2026-12-15

**One editor.** The Layout and Content tabs are merged: the page editor's **Content** tab
is the builder, and a section's words and images are edited right on it. No code changes
needed — see [1.x → 2.0](docs/UPGRADING.md#notes-per-version).

**Changed**
- **Edit a section on the canvas:** ✎ in its toolbar, a double-click, or right-click →
  **Edit…** opens its fields in a dialog over the dimmed page (Wagtail's own form for it).
  Changes apply **as you type**. Close it with **Done**, **✕**, **Esc** or a click outside;
  the canvas then scrolls to the section and outlines it for a moment.
- **Two columns for every block** in that dialog, at every level: short fields two per
  row; rich text, text areas, lists and groups full width; an unpaired field full width.
  No setting needed (`PRBLM_BUILDER_SITE_BLOCK_COLUMNS` still covers the rest of the admin).
- **Image fields** (in the dialog and in built-in blocks' forms everywhere): the preview is
  100px wide, its height following the image (at most 150px), and the title stays on one
  line, cut with … (full title on hover) — big images and long filenames no longer stretch
  the field or push its … menu outside it.
- The dialog can be **moved** (drag its title bar) and **resized** (any edge or corner, down
  to 420 × 300px); it stays put until the page reloads, and a button or a double-click on
  the title bar resets it. The mouse wheel over the dimmed page scrolls the page behind.
- The dialog is 60% of the screen wide (720–1100px) and at most 85% tall, and its fields
  use its full width (Wagtail's 840px form width doesn't apply there). Wagtail's dashed
  guide lines are quieter in it: none along the whole section, faint grey for groups, a
  little stronger for the group being edited.
- **Light and dark:** the builder (sidebar, canvas background, dialog, menus) takes its
  colours from Wagtail's theme, so it follows each user's light / dark / contrast choice;
  so does the Block library. Section previews keep the site's own look.
- The page title in the sidebar's Page tab is a normal-sized field.
- **Section settings** (`Meta.builder_settings`) are on a **Settings** tab in the dialog,
  next to **Content** (backgrounds as swatches), instead of a ⚙ popover.
- The page's other Content fields (title, intro, other StreamFields…) are in the sidebar's
  **Page** tab, for every page type.
- **Undo / redo** also covers typing: one step per field (a pause of about a second or
  moving to another field ends a step).
- The builder drives **Wagtail's own StreamField editor**, so Save draft / Publish save
  the page exactly as Wagtail does; auto-save and the unsaved-changes warning see every
  change. New pages are built directly, also on Wagtail 7.0 — no "Save draft now" first.
  Wagtail 8.1's auto-save therefore saves builder changes as you make them; set
  `WAGTAIL_AUTOSAVE_INTERVAL = 0` to keep them only on Save draft / Publish (see the guide).
- A refused save opens the section (or the Page tab) with the problem, scrolled to it.
- The builder renders in the editor page itself (no inner frame around it); each section's
  preview is rendered from its current, unsaved form values.
- **Block library:** each card says where its example comes from — "Example from:
  ⟨page⟩", "Example written in the block's code", "Built-in example", or "Placeholder —
  publish a page that uses this block to show real content here."
- **Demo text is tracked field by field.** A demo section someone partly edited lends only
  the fields they changed to other pages' new sections and the Block library (before, its
  leftover demo text counted as real content). Migration `prblm_builder.0002` adds the
  per-field record; sections recorded before keep working as before.

**Removed**
- The separate **Layout** tab, the sync between it and the Content tab, the "Save draft
  now" banner, the "Untitled page N" placeholder title and its publish question, the
  "Layout changes can't be saved" bar (if the builder can't connect to a future Wagtail,
  Wagtail's own StreamField editor is shown instead), the ⚙ popover and the
  `check-setting/` admin URL.
- Internals: `layout.py` (`reconcile`), `previews.demo_value`, `registry.check_setting`,
  `registry.settings_schema` (now `swatch_choices`), `registry.grouped_all_blocks`,
  `builder.html`. None of these were covered by the compatibility promise.
- Unused code for tablet / mobile canvas widths (there were no buttons to switch to them).

**Kept** — everything 1.x promised: settings, hooks, `LayoutBuilderPanel`,
`LayoutBuilderForm`, `BuilderSettingsMixin`, `builder_blocks()`, block options, template
tags, built-in blocks. A 1.x-style "Layout" tab set up by hand is merged automatically.

**Tests** are grouped by feature (`tests/test_editor.py`, `test_canvas.py`,
`test_demo_content.py`…) instead of by release.

## 1.0.0 — 2026-12-14

The first stable release: the Layout tab, demo content, previews, Block library and
built-in blocks as of 0.11, with a promise of what stays working through 1.x.

**Added**
- **[Versions and compatibility](docs/UPGRADING.md#versions-and-compatibility)**: which
  settings, hooks, classes, template tags and built-in block names 1.x keeps stable, and
  how deprecations work — an old name keeps working until 2.0, with a warning from
  `manage.py check` (`prblm_builder.W002` for renamed settings).
- If the Layout tab can't find Wagtail's page edit form (a future Wagtail changing its
  HTML), it shows a red bar — "Layout changes can't be saved on this Wagtail version" —
  instead of losing layout changes silently. The canvas only ever writes into that form
  (it used to fall back to any form on the page). The cosmetic admin tweaks (full-width
  canvas, Block library link) warn in the browser console when Wagtail's classes are missing.
- The plugin's version ("prblm-builder v1.0.0") at the foot of the admin's **Page builder**
  menu, like Wagtail's own version under Settings — handy when reporting a problem. The
  code reads its version from `prblm_builder.__version__` (an editable install's package
  metadata can be out of date).
- Python 3.15 (tested in CI; Wagtail's own `os.path.commonprefix` deprecation is ignored there).
- Package marked *Production/Stable*.

**Removed**
- 0.6's demo-content generator, its gradient placeholder images and the guesswork that
  recognised sections 0.6 had filled in. Such sections (from before 0.7) now simply count
  as edited. Sections added in the Content tab still show "Not edited yet" while they hold
  the block's default or `preview_value`.

## 0.11.0 — 2026-12-14

From testing 0.10.0 on three sites (Wagtail 8.1; one on Django 6.1 / Python 3.15).

**Fixed**
- **Sections that don't validate are no longer saved.** A section added in the Layout tab
  whose demo content failed one of the block's own rules (e.g. a required snippet chooser
  on a site with no snippets) was saved anyway, and the Content tab later refused the page
  over a section nobody had touched. Save / Publish now checks the arranged sections the
  way Wagtail checks the Content tab and names the section and field ("Section 3
  (Testimonials): testimonials.0: This field is required"); on newer Wagtail a draft may
  leave required fields empty, as in the Content tab.
- **Child page types keep their own fields.** When a page type and one inheriting from it
  both had a Layout tab, the child got the parent's editor (and lost its own fields, or
  its tab).
- Demo content:
  - a field that `preview_value` or the borrowed real section **gives, even empty**, is
    used as given — empty optional fields no longer get made-up text ("Bef 40 Afte");
  - **link blocks without a "link type" dropdown** (separate optional `page` / `document`
    / `url` / `relative` fields) get one destination, so they validate and preview;
  - Wagtail's **`ImageBlock`** keeps its image in the Block library and thumbnails, reuses
    the real section's image, and gets alt text;
  - a block's own **`get_preview_value()`** is used like `preview_value` (also a callable
    `preview_value`);
  - a `ListBlock` with **`default=[]`** starts empty;
  - **lists of snippets / choosers** have no empty picks and no repeats (fewer items when
    the site has fewer objects);
  - **`TableBlock`** gets a small table, so it previews.
- "Save draft now" titles a new page "Untitled page N" with a number no page's title or
  slug uses (it counted pages, which could repeat a title after deletions).

**Added**
- Blocks whose demo content still can't validate say **"Needs your content before
  publishing"** on their card in the Layout sidebar (the tooltip names the field).
- Errors are logged to the `prblm_builder` logger — a block that can't render, a failing
  hook, a page type that couldn't get the Layout tab — and "Preview unavailable" shows the
  error's message, not only its type.

## 0.10.0 — 2026-11-12

From testing 0.9.1.

**Added**
- **Padding on the canvas**: a selected section shows its padding (space inside its edge)
  as green stripes, "Padding · 64px", next to its margins in orange — the colours browser
  developer tools use. Only the section's outer element.
- **"Fill them in"**: while saved sections still hold demo text, a bar above the page says
  how many, with a button that opens the Content tab.

**Changed**
- After **Save draft / Publish** the editor reopens the tab you saved from (it always opened
  the Layout tab); a failed save still opens the tab with the error.
- Publishing a page still called "Untitled page N" asks in a centred dialog over a darkened
  page — **Rename it** / **Publish anyway** — instead of the browser's confirm box.

- **Demo content follows publishing**: previews, thumbnails and new sections pick up newly
  published content at once (they could take up to a minute), and the plugin no longer
  re-reads every published page each minute while editors work — only after a page is
  published, unpublished or deleted (and new images / documents when uploaded).

**Fixed**
- **Content tab → Layout tab**: sections added, deleted or moved in the Content tab didn't
  show on the canvas (only edited text did, and on Wagtail 7.0 nothing did). Now the canvas
  is rebuilt from the auto-saved draft ("Updating the layout…" meanwhile); without
  auto-save (Wagtail 7.0) a bar says to save, with **Save draft now**.
- Clicking **Publish** on an "Untitled page" could do nothing: a browser that was told to
  stop showing dialogs answered the confirm box with "Cancel" without showing it.
- The Content tab no longer shows the old sections for a moment after a layout change: it
  shows "Loading the new sections…" until the editor reloads onto it.

**Docs**
- Demo content uses published pages only; what happens when that page is deleted.

## 0.9.1 — 2026-11-12

From testing 0.9.0 on a Wagtail 7.0 site.

**Fixed**
- Deleting a page now also removes the demo-content records ("Not edited yet" markers) of
  its sections — except ones another page still has (e.g. a copy). New command
  `python manage.py prblm_builder_cleanup [--dry-run]` removes leftovers from before.

**Docs**
- Wagtail 7.0 has no auto-save: new sections show in the Content tab after you save the
  page (README requirements, Feature guide).
- The Feature guide says built-in blocks are always listed first, and how to focus on your
  own (the **Your site's** pill, or fold *Built-in blocks*).

## 0.9.0 — 2026-11-11

From installing 0.8 on an existing production site running **Wagtail 7.0 / Django 5.2**,
with a transparent fixed header, overlapping sections, Tailwind and Alpine.

**Compatibility**
- **Wagtail 7.0+ (below 9) is the only requirement** — no Django pin any more (Wagtail
  brings a matching one), so pip no longer refuses older projects or tries to upgrade them.
  Python 3.12+.
- Works on Wagtail 7.0: version-dependent imports live in `prblm_builder/compat.py`
  (`BlockGroup`, telepath); `BuilderSettingsMixin` does nothing before Wagtail 8.1 (the ⚙
  fields then also stay in the Content tab); migrations depend on
  `wagtailcore.0094_alter_page_locale` instead of Wagtail 8's `0098_apitoken`, and no longer
  read `settings.WAGTAIL_PAGE_MODEL` directly. Sites that already ran them are unaffected.
- CI also runs the tests on Wagtail 7.0 / Django 5.2; a test fails if a new migration
  depends on a newer wagtailcore migration.

**Added**
- **Overlap on the canvas** — `PRBLM_BUILDER_CANVAS_OVERLAP` (default `True`, also per site
  profile as `canvas_overlap`): a **transparent fixed/absolute header** lies over the first
  section like on the page, and sections pulled over a neighbour by **negative margins**
  overlap it (the neighbour shows through around them). Nothing is cut off any more — also
  with `False`, which stacks everything. The Block library cards no longer cut off such
  sections either.
- **Most used first** — `PRBLM_BUILDER_BLOCK_ORDER` (`"usage"` default, or `"alpha"`): blocks
  and groups in the Layout sidebar and Block library ordered by how many published pages
  use them (of that site, on multi-site projects).
- **`request.is_prblm_preview`** on every preview request, so analytics / tracking tags can
  skip themselves; PREVIEWS.md explains keeping analytics and SEO tags out of previews.
- **Documentation reorganised**: the README is now a short introduction with a 10-minute
  **Quick start**; everything else moved to `docs/` — a [Feature guide](docs/GUIDE.md) (every
  feature in order), [Settings](docs/SETTINGS.md), [Troubleshooting](docs/TROUBLESHOOTING.md)
  by topic, [Upgrading](docs/UPGRADING.md) and [Development](docs/DEVELOPMENT.md). New:
  **What the plugin adds to your admin**, **Uninstalling**, supported Wagtail versions per
  feature.

**Changed**
- Block library: the site switch is now **Preview as** tabs at the top (a dropdown above 5
  sites), shown **only with more than one Wagtail Site** (it used to appear for a single site
  when `PRBLM_BUILDER_PREVIEW_SITES` was set).
- Block library card headers: stronger contrast — blue-grey tint, dark divider, accent edge,
  darker text (WCAG AA).
- `PRBLM_BUILDER_LIBRARY_SCOPE = "all"` lists page types' StreamFields only — no longer the
  blocks of snippets, settings or menu apps.
- Real content borrowed for demos: the section with the **most filled fields** wins (then
  images, then length), not the one with the longest stored text.

**Removed**
- The full-screen builder (`/admin/page-builder/page/<id>/` without `?embed=1`), unlinked
  since 0.2, with its own save endpoint and "open in new tab" view: the address now opens
  the page editor, so pages change only through Wagtail's Save draft / Publish.

**Fixed**
- Block library: the back button is a larger chevron (it was a small text arrow) and goes
  to your admin's home page even when the admin isn't at `/admin/`.
- Demo content for fields with a required pattern (`RegexBlock`, validators — e.g. a
  "relative URL" menu item) now validates (`/`, `/page/`, `https://example.com/`…), so such
  blocks preview instead of "Couldn't preview".
- Canvas: a negative margin inside a section no longer disappears from the measured
  spacing (margins merge the CSS way: largest positive + most negative).

**Upgrade notes**
- Run `migrate` as usual (nothing new). If you installed 0.8 with `--no-deps` and patched it
  for older Wagtail, reinstall normally and drop the patches.
- Prefer the old stacked canvas? `PRBLM_BUILDER_CANVAS_OVERLAP = False`. A–Z order?
  `PRBLM_BUILDER_BLOCK_ORDER = "alpha"`.

## 0.8.0 — 2026-11-11

From testing 0.7 in a multi-site project (two Tailwind builds, Alpine, scroll-reveal
animations, per-page headers).

**Added**
- **Gaps between sections on the canvas match the page**: neighbouring sections' margins
  merge (the gap is the larger margin, not both added up), also between the header and the
  first section — except inside a flex / grid wrapper in your preview template, where they
  don't merge on the page either.
- **`class="prblm-canvas"`** on every preview's `<html>` (also with a preview template, which
  also gets `prblm_preview`), so you can show scroll-reveal / animated elements in previews
  with one CSS rule.
- **`PRBLM_BUILDER_REDUCE_MOTION`** (default `True`): animations and transitions finish
  instantly in previews.
- **`PRBLM_BUILDER_PREVIEW_BODY_ATTRS` / `_HTML_ATTRS`** (and `body_attrs` / `html_attrs` per
  site profile): attributes such as Alpine's `x-data` or `data-theme` on the preview's
  `<body>` / `<html>`, and on Builder pages that use your assets. Ignored with a preview
  template.
- **`PRBLM_BUILDER_PREVIEW_SITES` matching**: keys may also be the Site's name or a wildcard
  (`landing.*`), so one entry covers every environment. A site that matches nothing is marked
  in the Block library's Site switcher and logged once.
- **Release files** (`.github/workflows/release.yml`): pushing a `v*` tag runs the tests,
  checks the tag matches the package version, builds the wheel and source archive, and
  attaches them to the GitHub release (a draft is created if needed).
- **[docs/PREVIEWS.md](docs/PREVIEWS.md)**: step by step, make previews match your site. README:
  "Installing on servers".

- **Previews don't navigate**: clicking a link (or submitting a form) inside a preview —
  canvas, thumbnails, Block library — does nothing; script buttons still work.
- **Spacing on the canvas**: the selected section shows its margins as striped bands
  ("Space · 112px").
- **Kind filter** pills (All · Built-in · Your site's) in the Block library and the Layout
  sidebar; search always covers every kind.
- **Block library**: "Used on N pages" sits top right in a grey header strip that can't be
  mistaken for the section; with several sites, the Site switcher (shown whenever there's
  more than one Site) also counts usage per site, with an "All sites" choice.
- **Page tab** explains where this page's header / footer really come from — the page
  type's own code, the site's shared template (file name as a developer hint), a Headers /
  Footers entry, or none — instead of always naming the template setting.
- README: how block **groups** work (Wagtail's `group` option; "Other" without one).

**Upgrade notes**
- No migrations. See README → Upgrading → 0.7 → 0.8.

## 0.7.0 — 2026-11-11

**Demo content**
- Chosen **field by field**: the block's `preview_value` (it may now leave fields out — e.g.
  images, which can't be portable), real content of the same block, the field's default,
  then generated content. The result always passes the block's own validation, so a new
  section can always be saved.
- Real content is borrowed only from **published** pages, only from sections someone
  edited (never the plugin's own untouched demo sections), and only if it validates.
- Generated text is **neutral and labelled** ("Section heading", "Button label",
  "Short description … — replace this with one or two sentences of your own"), sized to
  the field (headings a few words, text a sentence, rich text a paragraph; `max_length`
  respected), numbered in lists, never repeated within a section.
- **Images fit the field**: wide photos for banners / heroes / backgrounds (never SVG or
  transparent images), square / SVG / transparent ones for logos and icons, taking turns
  in lists. When nothing fits, a labelled placeholder of the right shape is created once
  in a **Builder placeholders** collection.
- **Links**: one consistent link (its type and only that field), to a real page — works for
  the built-in link block and third-party ones such as wagtail-link-block.
- Lists use 3 items, or `min_num` if more, capped at `max_num`; a developer-set `default`
  is used. Documents stay empty unless required.

**Previews**
- `PRBLM_BUILDER_CANVAS_HEIGHT` (default 900): sections sized in `vh` look as on a real
  screen.
- A **fixed site header** is measured correctly on the canvas; published **Builder pages**
  start their sections below it (overridable with `--prblm-header-offset`).
- An empty header/footer takes no space on the canvas.
- Section heights are measured more robustly (collapsed margins, images, web fonts, DOM
  changes, device switching).
- `PRBLM_BUILDER_PREVIEW_TEMPLATE`: render previews inside your own base template (body
  attributes like Alpine's `x-data`, inline scripts, wrappers).
- `PRBLM_BUILDER_PREVIEW_SITES`: CSS / JS / body class / header / footer / template per
  Wagtail Site; the Block library gets a site switcher.
- `PRBLM_BUILDER_PREVIEW_CSS` / `_JS` accept dicts: `defer`, `async`, `type="module"`,
  `integrity`, `crossorigin`, `media`, inline code, import maps.

**Editor**
- Dropping a section back where it was no longer counts as a change.
- ⚙ settings: number fields get a number box with their limits; values are checked as you
  type; dropdowns with a default have no empty choice.
- Publishing a page still titled "Untitled page N" asks first (and warns after).
- When Wagtail's auto-save fails after a layout change, the banner says the layout isn't
  saved yet.
- Block library: **All / Used on pages / Not used yet** filter and "Used on N pages" with
  links; search includes descriptions; with `LIBRARY_SCOPE = "all"` each block shows where
  it comes from.
- Two-column forms switch to one column below 720px of form width.

**Docs**
- README: setup for previews (load order, preview template, several sites, `vh`, fixed
  headers, the `prblm_builder_chrome_for_page` hook), where demo content comes from, links
  that work outside GitHub.

**Upgrade notes**
- Run `python manage.py migrate` (new table `prblm_builder_seededsection`).
- See README → Upgrading → 0.6 → 0.7.

## 0.6.0 — 2026-11-10

**Added**
- The **Layout** tab is the **first tab** in the page editor, for new and existing pages.
- **Layout and Content tabs stay in sync:** ⚙ settings update the Content tab at once (and
  the other way round); on a saved page, opening the Content tab after adding / removing /
  moving sections waits for Wagtail's auto-save and reloads onto the Content tab with the
  new sections; switching back to Layout after Content edits refreshes the canvas. New
  pages, and sites with auto-save off, keep the "Save draft now" banner.
- **Two-column block forms:** short fields side by side, long text / rich text / lists /
  grouped fields full width, an unpaired field full width, everything filling its column;
  the block settings area in two columns with a divider while open; one column on narrow
  forms. Done in CSS, so it shows instantly (no flicker when a block or list item is added).
  Always on for the built-in blocks and the Theme page.
- Setting **`PRBLM_BUILDER_SITE_BLOCK_COLUMNS`** (default `False`): `True` uses the same
  layout for your own blocks.
- **Built-in blocks are shielded from the site's CSS:** inside a block every element starts
  from the browser defaults, so global site rules (Tailwind's reset, `p`, `ul`, `a`,
  `header` rules…) no longer change how built-in blocks look.
- **Builder pages load the site's CSS / JS** (`PRBLM_BUILDER_PREVIEW_CSS` / `_JS`, body
  class) when they show the site's own header / footer or contain the site's own blocks.
- `from prblm_builder.blocks import LinkBlock` — reuse the built-in link block in your own
  blocks (example in docs/EXAMPLES.md).
- **[docs/EXAMPLES.md](docs/EXAMPLES.md):** copy-paste page models and blocks for every
  feature, checked by the test suite (`tests/examples/`).

**Fixed**
- Opening a page no longer creates an auto-saved draft when nothing changed.
- After a failed save, the editor opens the tab holding the first error (it could be hidden
  behind the Layout tab).
- The Layout sidebar always opens on **Sections** (it remembered **Page** for the rest of
  the browser session).
- On a Builder page using the site's own header / footer, it showed unstyled.
- The canvas and Block library files are version-stamped, so browsers load the new ones
  after an upgrade (no hard refresh needed).
- **Wagtail's preview** of a Builder page showed the site's header / footer and own blocks
  unstyled: the site's CSS / JS were linked with the Site's hostname, which Wagtail's
  preview uses but the browser may not. They're now linked as `/static/…`.
- A **new section on the canvas** showed shortened text while the full text was saved (and
  shown by Wagtail's preview). The canvas now shows exactly what's saved; only the Block
  library and sidebar thumbnails shorten long text.
- A **gap under the header** on the canvas when the header is a plugin header.
- **The same block under different names** (e.g. `hero_section_home` on your HomePage and
  `hero1` in `PRBLM_BUILDER_PAGE_EXTRA_BLOCKS`) is now one block: it borrows the same real
  content for demos (with its snippets and pages), gets a sidebar thumbnail, and is listed
  once in the Block library. Blocks are matched by class.
- **Third-party blocks** (e.g. `wagtail-link-block`) could get demo content their own
  validation rejects, so the page didn't save — with the error on a field that block hides.
  Generated demo content is now checked against the block's validation (and link / phone
  fields get valid values).
- Generated demo content fills snippet choosers with an existing snippet.

**Upgrade notes**
- No migrations.

## 0.5.0 — 2026-11-09

**Added**
- **Section settings (⚙):** fields listed in a block's `Meta.builder_settings` get a ⚙ button
  on the section in the Layout tab — a small panel (choices, colour swatches for
  backgrounds, on/off, short text); the canvas updates live; saved with the page.
  `prblm_builder.mixins.BuilderSettingsMixin` moves those fields into Wagtail's collapsed
  settings area in the Content tab. Built-in blocks use it for background + anchor ID.
- The ⚙ background swatches of built-in blocks show the **site's Theme colours** (own blocks
  show the names only); the "Muted (soft grey)" option is now just "Muted".
- **Copy & paste** sections within a page: Copy from the toolbar or Ctrl/⌘+C; paste with the
  **right-click menu** (Paste above / below — it also has Duplicate, Settings, Move, Delete)
  or Ctrl/⌘+V.
- **Page tab** in the Layout sidebar (Sections | Page). Builder pages choose their header
  and footer there — one dropdown each — instead of four fields in the Content tab. On the
  site's own page types it explains where the header and footer come from.
- Wagtail block **`preview_value`** is used first for previews and new sections;
  **`description`** shows in the Block library and sidebar. All built-ins have descriptions.
- **Simpler links** in built-in blocks: Label → *Link to* (page, web address, section on this
  page, document, email, phone) → only that field. Old links keep working.
- **Tooltips** on the section toolbar buttons (instant, on hover or keyboard focus).
- Section toolbar: one set of line icons (chevrons for move up/down, a distinct duplicate
  icon), 17px icons in the same 26px buttons; it always shows the same buttons.
- Developers: hooks `prblm_builder_page_options`; model attribute `builder_layout_panels`.

**Fixed**
- The Layout tab showed the **published** page instead of the **latest draft**; it now works
  on the draft (canvas, previews, header/footer, standalone save), like Wagtail's editor.
- "Not edited yet" disappeared after the first normal save (Wagtail stores empty text as
  `""` and adds `data-block-key` to rich text) — now ignored.
- The "Wider preview" button covered the first section's toolbar; it's now bottom-right.

**Upgrade notes**
- `migrate` (built-in block definitions only). Projects using `builder_blocks()` should run
  `makemigrations` once (an "Alter field", no data change).

## 0.4.1 — 2026-11-09

**Fixed**
- Sidebar titles in the Block library ("Built-in blocks", "Your site's blocks" and the
  group titles) and in the Layout tab's sidebar no longer have side margins: they now line
  up with the search box, and the fold arrows with its right edge.

## 0.4.0 — 2026-11-09

**Changed**
- **Headers & Footers** replace 0.3's single *Header & footer* page: create as many as you
  like under *Page builder → Headers / Footers*, mark one of each as the **site default**.
  `migrate` moves existing content over automatically.
- **Builder page** chooses its header and footer: site default, a specific one, the site's
  own template, or none.

**Added**
- Layout tab: after any change, a banner explains that new sections appear in the Content
  tab once saved, with **Save draft now** (fills "Untitled page N" if the title is empty).
  A failed save keeps the arrangement.
- Foldable groups (built-in / site blocks and each group) in the Layout sidebar and the
  Block library, synced between the library's sidebar and previews, remembered per browser.
- `PRBLM_BUILDER_PAGE_PARENTS` — allow Builder pages under page types that restrict their
  children.
- `PRBLM_BUILDER_PAGE_EXTRA_BLOCKS` — the site's own blocks on the Builder page, without
  migrations inside the plugin.
- `{% prblm_header "Name" %}` / `{% prblm_footer "Name" %}` to pick one by name.
- Developers: `prblm_builder_chrome_for_page` hook (a page type decides its own canvas
  header/footer).

**Fixed**
- Canvas empty-state text no longer mentions a pencil button in the Layout tab.

## 0.3.0 — 2026-11-09

**Built-in blocks (new, optional app `prblm_builder.blocks`)**
- 21 ready-made sections: Header, Footer, Hero, Page banner, Text, Text + image, Features,
  Cards, Steps, Quote, Testimonials, Logo strip, Stats, Call to action, FAQ, Pricing,
  Gallery, Video, Team, Contact info, Divider. Fully self-contained CSS/JS (loaded once
  per page by `{% prblm_assets %}`), pre-filled explanatory content, four section
  backgrounds, anchor IDs, 50 line icons, labelled image placeholders.
- **Theme** page (Page builder → Theme): colours, fonts, roundness, content width.
- **Header & footer** page: one site-wide header/footer, shown around the builder canvas
  and available on any template via `{% prblm_header %}` / `{% prblm_footer %}`.
- Ready-made **Builder page** type (hide with `PRBLM_BUILDER_PAGE_TYPE = False`) and the
  `builder_blocks(exclude=…, only=…)` helper for your own page models.

**Breaking**
- Removed `PRBLM_BUILDER_SEED_NEW_BLOCKS`: new blocks always start with content. A
  project that still sets it gets a startup warning (`prblm_builder.W001`).

**Added**
- "Not edited yet" badge on canvas sections that still hold their demo content.
- "Page builder" section in the admin sidebar; the Block library moved there from
  Settings. The Block library groups *Built-in blocks* and *Your site's blocks*.

**Fixed**
- `PRBLM_BUILDER_DEMO = False` now also hides the Block library menu item (Wagtail caches
  menus, so the old check only ran once at startup).
- A site block and a built-in block with the same name no longer collide in the Block
  library or in demo content.

**Developers**
- New hook `prblm_builder_chrome(kind, request, page)` lets an app supply the canvas
  header/footer; new hook `register_prblm_builder_menu_item` adds items to the
  Page builder menu.
- The shipped generic tests pick a page model with a `rich_text` block.

## 0.2.0 — 2026-11-08

**Block selection**
- The Block library now lists the same blocks as the Layout palette (top-level blocks of
  builder-enabled page fields). Blocks used only nested inside others, or only in
  non-page StreamFields, no longer appear. *Behaviour change* — set
  `PRBLM_BUILDER_LIBRARY_SCOPE = "all"` for the old project-wide list.
- A block can opt out with `class Meta: builder = False`.
- New `PRBLM_BUILDER_EXCLUDE_BLOCKS`: hide blocks by name or dotted class path.
- Blocks that error or render nothing are listed in a collapsed "Couldn't preview"
  section of the Block library, with the reason, instead of an empty/red card.

**New settings**
- `PRBLM_BUILDER_SEED_NEW_BLOCKS` — `False` makes new blocks start empty (text fields
  `""`, never `"None"`), with a "New …" placeholder on the canvas.
- `PRBLM_BUILDER_CANVAS_WIDTH` — desktop width sections render at (default 1280).
- `PRBLM_BUILDER_PLACEHOLDER_IMAGES` — `False` stops the plugin adding placeholder images.
- `PRBLM_BUILDER_LIBRARY_SCOPE` — `"builder"` (default) or `"all"`.
- `PRBLM_BUILDER_ADMIN_TWEAKS` — `False` turns off the parts that hook into Wagtail
  admin internals (full-width Layout tab, editor-header link).

**Other**
- Header/footer templates on the canvas now get `page` / `self` (the page being edited).

## 0.1.0 — 2026-11-08

First public release.

- **Layout tab** in the Wagtail page editor: drag the site's own StreamField blocks onto a
  canvas, reorder / duplicate / delete, undo/redo, desktop-scaled live previews.
- **Auto-attach** to every page model with a buildable StreamField (default `body`) — no
  per-model code.
- **Ride-along save**: the arrangement saves with the page's own Save draft / Publish.
- **Works on new, unsaved pages.**
- **Block library**: admin page previewing every block with realistic demo content
  (real site content where available, otherwise synthesised).
- Requires **Wagtail 8.1+**, **Django 6.1+**, **Python 3.12+**.
