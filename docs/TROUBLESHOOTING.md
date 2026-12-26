# Troubleshooting

Find the symptom under its topic. Still stuck? Open the **Block library** — blocks that
can't be previewed are listed at the bottom with the reason — and check the
[Feature guide](GUIDE.md).

- [Installing and upgrading](#installing-and-upgrading)
- [The builder and saving](#the-builder-and-saving)
- [Which blocks show up](#which-blocks-show-up)
- [Previews and the canvas](#previews-and-the-canvas)
- [Demo content and the Block library](#demo-content-and-the-block-library)
- [Built-in blocks](#built-in-blocks)
- [Fixed in older versions — upgrade](#fixed-in-older-versions--upgrade)

## Installing and upgrading

| Symptom | Likely cause / fix |
|---|---|
| Which version is running? | Open **Prblm Builder** in the admin menu: the version is at the foot of the menu (e.g. "prblm-builder v2.0.1"; 1.0+). Wagtail's is under **Settings**. Also `python -c "import prblm_builder; print(prblm_builder.__version__)"`. |
| `pip install` leaves the old version | Same version number already installed → add `--force-reinstall --no-deps`. |
| Canvas blank on a server | `collectstatic` not run. |
| Warning `prblm_builder.W001` | Remove `PRBLM_BUILDER_SEED_NEW_BLOCKS` from your settings. |
| Error importing `builder_blocks` / `No installed app with label 'prblm_builder_blocks'` | Add `"prblm_builder.blocks"` and `"wagtail.contrib.settings"` to `INSTALLED_APPS`, then `migrate`. |
| Error `prblm_builder_blocks.E001` on startup | Add `"wagtail.contrib.settings"` to `INSTALLED_APPS`. |

## The builder and saving

| Symptom | Likely cause / fix |
|---|---|
| No builder on a page type | Its StreamField isn't called `body` → set `PRBLM_BUILDER_FIELD_NAMES`, or check `PRBLM_BUILDER_PAGE_MODELS`. The Block library lists every page type without the builder with the reason, and the page type's editor says so at the top. |
| "This page type has no sections, so it uses Wagtail's normal form" at the top of an editor | That page type has no StreamField the builder builds on (e.g. its `body` is a rich text field). The "For developers" line says why. To show it on a canvas anyway, list it in `PRBLM_BUILDER_PAGE_CANVAS` ([the page canvas](GUIDE.md#pages-without-sections-the-page-canvas)). |
| Page canvas: clicking a part of the page does nothing / no outline on hover | The plugin didn't find that field's value there (unusual date format, a value changed by a filter, text built from several fields). Edit it in the sidebar's Page list, or mark the place with `{% prblm_field page "field_name" %}…{% endprblm_field %}`. |
| Page canvas: the wrong field opens (e.g. a menu item opens the title) | The same words show in two places. Header and footer are left out; if yours aren't top-level `<header>` / `<footer>`, set `PRBLM_BUILDER_HEADER_SELECTOR` / `_FOOTER_SELECTOR`. Or mark the right place with `{% prblm_field %}`. |
| Page canvas: "The page isn't updated while a field can't be used" | A field holds a value the page can't be built with yet (e.g. a half-typed date). Finish typing it; the page updates again. |
| Page canvas: "The page can't be shown here right now, so this is Wagtail's normal form" | The page's template raised an error while rendering the unsaved form (the error is named; the traceback is in the `prblm_builder` log). Open Wagtail's preview: the same error usually shows there. |
| Where did the title (or another Content field) go? | The sidebar's **Page** tab: the page's fields that aren't sections. |
| A red message: "The builder couldn't connect to this Wagtail version's section editor" | It couldn't find Wagtail's StreamField editor — usually a Wagtail version newer than this plugin supports. The sections are shown in Wagtail's own editor instead; edit and save them as usual, and check for a prblm-builder update. |
| `/admin/page-builder/page/<id>/` opens the page editor | Expected: the builder is part of the page editor (its Content tab). |
| Save/Publish is refused and the editor opens a section | That section has a field Wagtail doesn't accept — often demo content that couldn't fill a required field (e.g. a snippet chooser with no snippets yet). Fill it in, or remove the section. On Wagtail 8.1+ a draft may leave required fields empty. |
| A sidebar card says "Needs your content before publishing" | Its demo content can't pass the block's validation (the tooltip names the field). Add it and fill that field in, or give the block a `preview_value` / create the missing snippet. |
| A section from an old version no longer shows "Not edited yet" | Expected since 1.0 for sections filled in before 0.7: they count as edited. Fill them in or leave them — nothing else changes. |
| Paste is greyed out in the right-click menu | Copy a section first — copy & paste work within the same page. |
| My changes are still there after a refresh, though I didn't save | Wagtail 8.1+ auto-saves a draft a moment after each change. To keep changes only on Save draft / Publish (and be asked before a refresh loses them), set `WAGTAIL_AUTOSAVE_INTERVAL = 0` — a Wagtail setting, for the whole admin. See [Using the builder](GUIDE.md#arrange-sections). |
| Undo puts back more (or less) text than I expected | Undo goes back one field at a time: a pause of about a second, or moving to another field, ends a step. |
| Wagtail's preview doesn't seem to show a new section | It was added where you dropped it — scroll the preview. On a long page it's often below the visible part. |

## Which blocks show up

| Symptom | Likely cause / fix |
|---|---|
| A block is missing from the palette | It has no `template`, or it's hidden (`builder = False`, `PRBLM_BUILDER_EXCLUDE_BLOCKS`, template prefix). |
| The Block library shows the same name twice, e.g. "Hero section (HeroSectionBlock)" and "Hero section (InnerPageHeroBlock)" | Expected since 2.1: two page types give that name to different blocks. Each card says which page types it can be added on. |
| A block from the library isn't in a page's palette | It's for other page types: see **Can be added on** on its card. |
| A non-section block (link, button) shows up | It's a top-level option of a page `body` field → hide it with `builder = False` or `PRBLM_BUILDER_EXCLUDE_BLOCKS`. |
| `PRBLM_BUILDER_EXCLUDE_BLOCKS` has no effect | You used a bare class name (`"LinkBlock"`) — use the StreamField name (`"link"`) or the full path (`"core.blocks.LinkBlock"`). See [Hiding a block](GUIDE.md#hiding-a-block). |
| My blocks are all listed under "Other" | Give them a `group` (`class Meta: group = "Heroes"`) — see [Groups](GUIDE.md#groups). |
| No **Settings** tab in my block's section dialog | List the fields in the block's `Meta.builder_settings`. |
| `PRBLM_BUILDER_SITE_BLOCK_COLUMNS = True` changes nothing | Hard-refresh the admin (Ctrl+Shift+R). Two columns apply to StructBlock forms; a plain text/rich-text block has a single field. (In the builder's section dialog every block already has two columns; the setting is for the rest of the admin.) |

## Previews and the canvas

| Symptom | Likely cause / fix |
|---|---|
| Previews are unstyled | `PRBLM_BUILDER_PREVIEW_CSS` not set or wrong path (relative to `static/`) — or set `PRBLM_BUILDER_PREVIEW_FROM_PAGE = True` to take the CSS from your real page. |
| Fonts missing in previews; `base.html` inlines them with `{% include %}` | `PRBLM_BUILDER_PREVIEW_FROM_PAGE = True`, or add `{"template": "fonts.css.html"}` to `PRBLM_BUILDER_PREVIEW_CSS`. See [CSS kept in a template](GUIDE.md#scripts-and-stylesheets). |
| Prose sections run the full width on the canvas; on the page they sit in a column | The column comes from your page template's wrapper → `PRBLM_BUILDER_PREVIEW_FROM_PAGE = True` puts sections inside it. |
| No header / footer on the canvas: they're written into `base.html` | `PRBLM_BUILDER_PREVIEW_FROM_PAGE = True` takes them from the page; if they aren't top-level `<header>` / `<footer>`, set `PRBLM_BUILDER_HEADER_SELECTOR` / `_FOOTER_SELECTOR`. |
| "Previews couldn't use the real page" above the sections, or in the Block library | Rendering the page for `PRBLM_BUILDER_PREVIEW_FROM_PAGE` failed (the error is shown, the traceback is in the `prblm_builder` log); previews use the preview settings meanwhile. Open the page itself or Wagtail's preview: the same error usually shows there. |
| The real-page header is the wrong one (e.g. an article's) or missing | Set `PRBLM_BUILDER_HEADER_SELECTOR` to a CSS selector for it (`""` = none). |
| The page's title / intro (above the sections) shows in Wagtail's preview but not on the canvas | The canvas shows what your template renders around the sections only with `PRBLM_BUILDER_PREVIEW_FROM_PAGE = True` (2.2). Edit those fields in the sidebar's **Page** tab. |
| The site's header (or a menu) shows twice: as the header and again above the sections | It isn't a top-level `<header>` in your page → set `PRBLM_BUILDER_HEADER_SELECTOR` (same for footers below the sections). |
| Clicking the title or intro on the canvas doesn't edit it | Expected: the page's own content is read-only on the builder's canvas; the click opens the **Page** tab, where the fields are. |
| Previews stay narrow after closing Wagtail's preview panel | Fixed in 2.2 — upgrade; until then, reload the editor. |
| On a phone the page on the canvas is very small | Expected: it's the desktop page, scaled to the screen. Pinch to zoom in; tap a section, then tap it again to edit it. |
| Where's the "Wider preview" button? | Replaced in 2.2 by the **‹ Hide** button next to the sidebar's tabs; the round button at the canvas's top left brings the sidebar back. |
| "Previews may not look like the site" in the Block library | A real page of yours loads stylesheets `PRBLM_BUILDER_PREVIEW_CSS` doesn't (or the other way round): update the setting, or use `PRBLM_BUILDER_PREVIEW_FROM_PAGE = True`. |
| Gaps between sections differ from the page (Tailwind `space-y-…` on the wrapper) | Expected with the real-page mode too: only each section's own margins count. |
| Fonts/colours differ from the site | Your CSS relies on `<body>` classes → set `PRBLM_BUILDER_PREVIEW_BODY_CLASS`. |
| A section is blank or half-faded on the canvas | A scroll / entrance animation that never fires in a preview: add `.prblm-canvas .your-class{opacity:1 !important;transform:none !important}` — see [Animations](GUIDE.md#animations-and-scroll-effects). |
| Clicking a link in a preview does nothing | Expected — previews don't navigate. Open the page itself (or Wagtail's preview) to follow links. |
| Previews of one site use another site's (or the global) CSS | Its hostname isn't a key in `PRBLM_BUILDER_PREVIEW_SITES`: use the Site's name or a wildcard (`"landing.*"`). The Block library's **Preview as** tabs mark sites with no match (\*). |
| `showModal is not defined` (Alpine) in previews, without a preview template | Set `PRBLM_BUILDER_PREVIEW_BODY_ATTRS = {"x-data": "{ showModal: false }"}`. |
| A tall section (`min-h-[70vh]`, `h-screen`) looks short or very tall on the canvas | Set `PRBLM_BUILDER_CANVAS_HEIGHT` to the screen height you design for (default 900). |
| The first section is hidden under my fixed header on a Builder page | It's padded automatically; if your header appears late (e.g. built by JS), set `:root{--prblm-header-offset:128px}` in your CSS. |
| Alpine errors (`showModal is not defined`) or missing `<body>` attributes in previews | Use a [preview template](GUIDE.md#your-own-preview-template) that extends your `base.html`. |
| Several sites, but previews use one site's CSS | Set per-site CSS / templates in [`PRBLM_BUILDER_PREVIEW_SITES`](GUIDE.md#several-sites). |
| A library or CDN script must load before mine / with `defer` / as a module | Order the list (it's the load order) and use dict entries — see [Scripts and stylesheets](GUIDE.md#scripts-and-stylesheets). |
| White header text invisible above the canvas | With `PRBLM_BUILDER_CANVAS_OVERLAP = False` a transparent fixed header is stacked on white — give it a background under `.prblm-canvas`, or leave the overlap on (the default) so it lies over the first section. |
| Analytics count page views from the editor | Previews render your template: skip tracking tags with `{% if not prblm_preview %}` or `request.is_prblm_preview` — see [docs/PREVIEWS.md](https://github.com/prblmcodes/prblm-builder/blob/main/docs/PREVIEWS.md#keep-analytics-and-seo-tags-out-of-previews). |
| `PRBLM_BUILDER_ADMIN_TWEAKS` seems to do nothing | Look in the **page editor**: the builder's width and the "Block library" button in the top-right header. If that button never appears even with `True`, please open an issue. |
| Full-width tab / header link broke after a Wagtail upgrade | Set `PRBLM_BUILDER_ADMIN_TWEAKS = False` and open an issue. |

## Demo content and the Block library

| Symptom | Likely cause / fix |
|---|---|
| `/demo` gives 404 | The Block library lives under the admin: `/admin/page-builder/demo/`. |
| Block library 404 at the right address | `PRBLM_BUILDER_DEMO = False` is set. |
| Demo content shows "Section heading", "Button label"… | Expected when the block isn't used on any published page yet: neutral text so placeholder copy is easy to spot. Set `preview_value`, or publish a page that uses the block. |
| A "Builder placeholders" image collection appeared | Placeholder images shaped for banners / logos / photos, created when no library image fits a demo field. Delete them any time, or set `PRBLM_BUILDER_PLACEHOLDER_IMAGES = False`. |
| My `preview_value` has no image and the section still saves | Expected — missing fields are filled from real content or generated (images: a fitting library image or placeholder). |
| A block is listed under "Couldn't preview … doesn't pass the block's validation" | Even with the gaps filled, its demo content fails one of its own rules (the field is named). Usually a required field the plugin can't fill (e.g. a required image with placeholders off). |
| A "Not edited yet" section shows generic text though the block is used on my site now | Expected — a section is filled once, when added. Edit it (✎ on the section), or remove it and add it again to get today's best content. |
| A block always shows under "Couldn't preview: … This field is required" | A field with a pattern no common value fits — give the block a `preview_value`. |
| "Preview unavailable: …" or a block under "Couldn't preview: Error while rendering" | The block's template raised an error (its type and message are shown). The full traceback is logged to the `prblm_builder` logger (warning level) — make sure your `LOGGING` shows it. |
| `PRBLM_BUILDER_PLACEHOLDER_IMAGES` does nothing | Expected when your image library has images — it only applies to an empty library. |

## Built-in blocks

| Symptom | Likely cause / fix |
|---|---|
| Built-in blocks not in a page's palette | They must be in that page's StreamField: use the **Builder page**, or add `builder_blocks()` to your model and run `makemigrations` + `migrate`. |
| Your site's header looks unstyled on a Builder page | Set `PRBLM_BUILDER_PREVIEW_CSS` (and `_JS`) to your site's files — Builder pages load them when they show your site's header/footer. |
| No "Builder page" in *Add page* | `prblm_builder.blocks` not installed / not migrated, or `PRBLM_BUILDER_PAGE_TYPE = False`. |
| Theme changes don't affect my own blocks | Expected — the Theme only styles the built-in blocks. |
| Site-wide header not on my live pages | Add `{% load prblm_blocks %}{% prblm_header %}` to your base template (the Builder page shows it automatically). |
| Builder page only offered at the top level, not under Home | Your home page type restricts its children: add `PRBLM_BUILDER_PAGE_PARENTS = ["home.HomePage"]`. |
| `ImproperlyConfigured: PRBLM_BUILDER_PAGE_EXTRA_BLOCKS …` | A block path can't be imported, an entry isn't a `("name", "path")` pair, or a name clashes with a built-in block. The message says which. |
| A "Snippets" menu appeared | Headers and Footers are stored as snippets; Wagtail lists them there too. |
| Built-in blocks look unstyled on my own live pages | Add `{% load prblm_blocks %}` and `{% prblm_assets %}` to your `base.html` `<head>`, after your own CSS. |

## Fixed in older versions — upgrade

Each row names the version that fixed it; on an older version, [upgrade](UPGRADING.md).

| Symptom | Likely cause / fix |
|---|---|
| The Block library shows one card for two different blocks that share a name | Fixed in 2.1.0. Upgrade. |
| In the sidebar's **Page** tab, a folded panel can't be opened (no arrow to click) | Fixed in 2.0.1: the fold arrow sits in the panel's heading. Upgrade. |
| An empty chooser (page, document, video…) in the section dialog shows an empty row stacked over **Choose…** | Fixed in 2.0.1. Upgrade. |
| Page tab fields stick out past the sidebar on pages with comments | Fixed in 2.0.1. Upgrade. |
| The Page tab says a header is "built into the page, not shared" though a hook renders the site's shared header | Since 2.0.1 the note says the page type sets it in code; a hook can return `prblm_builder.chrome.Shared(html, template=…)` to have it called the shared header — see [Choosing the header/footer per page type](GUIDE.md#choosing-the-headerfooter-per-page-type-in-code). |
| `pip` wants to upgrade (or refuses) Wagtail/Django | Fixed in 0.9.0: the plugin only needs Wagtail 7.0+. Upgrade the plugin. |
| `ImportError … BlockGroup` / `No module named 'wagtail.admin.telepath'` / `NodeNotFoundError … 0098_apitoken` | Wagtail older than 8.1 with plugin 0.8 or earlier → upgrade to 0.9.0. |
| `makemigrations` wants to alter my page's `body` after upgrading to 0.5 | Expected if you use `builder_blocks()`: the built-in link fields changed. Run it; no data changes. |
| Clicking **Publish** on an "Untitled page" does nothing | Fixed in 0.10.0 (the question used the browser's confirm box, which a browser can block silently). Upgrade. |
| The editor always reopens on the Layout tab after saving (1.x) | Fixed in 0.10.0: it reopens the tab you saved from. |
| The Content tab shows old sections for a moment after changing the layout | Fixed in 0.10.0: it shows "Loading the new sections…" until the editor reloads. |
| A child page type lost its own fields (only the parent's show) | Fixed in 0.11.0: the Layout tab made for a parent page type was handed down to its child types. Upgrade, then drop any `PRBLM_BUILDER_PAGE_MODELS` workaround if you added one for this. |
| A section's top is cut off, or it doesn't overlap the section above like on the page | Fixed in 0.9.0 (negative margins). Upgrade. |
| A link block without a "link type" dropdown, `ImageBlock` images, empty optional fields filled with text ("Bef 40 Afte"), `get_preview_value()` ignored, `TableBlock` under "Couldn't preview" | Fixed in 0.11.0. Upgrade. |
| White header text invisible above the canvas (overlap on) | Fixed in 0.9.0: a transparent fixed header lies over the first section. Upgrade. |
| Sections added or deleted in the Content tab don't show in the Layout tab (Wagtail 8.1+) | Fixed in 0.10.0. Upgrade. |
| My header / own blocks unstyled in Wagtail's **preview panel** but fine on the canvas | Fixed in 0.6.0 (the site's CSS was linked with the Wagtail Site's host name). Upgrade. |
| The same block appears twice in the Block library, or looks different on the Builder page | Fixed in 0.6.0 (blocks are now matched by class, not name). Upgrade. |
| The page won't save after adding a section (e.g. with wagtail-link-block or a `preview_value` missing a required field), no error visible | Fixed in 0.6.0 / 0.7.0 (demo content always passes the block's own validation). Upgrade; remove the section added before and add it again. |
| A new section copies content from a forgotten draft or demo page | Fixed in 0.7.0: real content comes only from published pages and edited sections. |
| A gap between the header and the first section on the canvas | Fixed in 0.6.0 (and for fixed headers in 0.7.0). Upgrade. |
| "Layout changed" appears after dragging a section and dropping it in the same place | Fixed in 0.7.0. |
| The Page tab names a template, but editing it doesn't change this page's header | Fixed in 0.8.0: when a page type decides its own header in code, the Page tab says so instead of naming the site template. |
| Gaps between sections on the canvas are bigger than on the page | Fixed in 0.8.0 (margins merge like on a page). Inside a flex / grid wrapper in your preview template they don't merge — like the live page. |
