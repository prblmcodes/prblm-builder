# Feature guide

Everything prblm-builder does, one feature at a time. New here? Do the
[Quick start](../README.md#quick-start) first — it gets the builder working in a few
minutes; then come back for what you need.

1. [Using the builder](#1-using-the-builder) — and the page canvas for pages without sections
2. [Which blocks show up](#2-which-blocks-show-up) — groups, hiding blocks
3. [The Block library](#3-the-block-library)
4. [Demo content](#4-demo-content) — `preview_value`, descriptions, where demo content comes from
5. [Section settings](#5-section-settings)
6. [Previews that match your site](#6-previews-that-match-your-site) — from the real page, CSS, JS, preview template, several sites
7. [Built-in blocks (optional)](#7-built-in-blocks-optional) — 21 sections, Builder page, Theme, Headers & Footers
8. [A complete setup for an existing site](#8-a-complete-setup-for-an-existing-site)
9. [How it works](#9-how-it-works)
10. [What the plugin adds to your admin](#10-what-the-plugin-adds-to-your-admin)
11. [Uninstalling](#11-uninstalling)

Every setting: [SETTINGS.md](SETTINGS.md). Problems: [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
Copy-paste code for each feature: [EXAMPLES.md](EXAMPLES.md).

### New in 2.2

What changed, and why — each links to its full description below.

- **More room for the canvas.** The sidebar's **‹ Hide** button slides it away and a
  round **›** button brings it back ([On the canvas](#on-the-canvas)); the canvas
  re-fits whenever its space changes (Wagtail's preview or comments panel, the menu).
  *Why:* checking a layout at full width shouldn't mean resizing the window.
- **Works on phones** ([On a phone](#on-a-phone)): the sidebar becomes a full-screen
  sheet opened from a bottom bar, sections move with buttons. The Block library shows
  phone previews by default there, and Desktop / Tablet at their real width, scaled
  ([The Block library](#3-the-block-library)). *Why:* editors fix typos from their phone.
- **The page's own content on the canvas** — title, intro or other fields your template
  shows around the sections, read-only, with
  [previews from the real page](#previews-from-the-real-page). *Why:* the canvas should
  look like the page, not only its sections.
- **Header / Footer designs** — 3 of each, picked from a gallery when adding one and
  switchable later without losing content ([Headers & footers](#headers--footers)).
- **A live preview on the Header / Footer form** — updates as you type, Desktop /
  Tablet / Phone, click a text to jump to its field
  ([Editing a header or footer](#editing-a-header-or-footer)). *Why not on the page
  canvas?* A header is shared by many pages and saved apart from them: editing it inside
  one page would change every page without it being obvious.
- **Your site's own header / footer templates as Headers / Footers**, several by name
  ([Your site's own header and footer](#your-sites-own-header-and-footer)). *Why:* a site
  that already has its header in a template shouldn't have to rebuild it from blocks.
- **"Prblm Builder"** is the admin menu's name (`PRBLM_BUILDER_MENU_LABEL` changes it),
  and Wagtail's comment buttons sit in the label row, so fields use the full width.

Upgrading from 2.1: run `migrate` — see [UPGRADING.md](UPGRADING.md).

## 1. Using the builder

Open any page in the editor: the **Content** tab is the builder. The left sidebar lists the
sections you can add; the right side is the page, rendered at desktop width and scaled to
fit. There is no separate tab for the words and images: you edit a section right there.

### Arrange sections

- **Add:** drag a section from the sidebar onto the page, or click it to add it at the end.
- **Move, duplicate, delete:** hover a section for its toolbar (drag handle, up / down,
  ✎ edit, copy, duplicate, delete), or right-click it for the same actions plus **Paste
  above / below**.
- **Copy & paste:** **Copy** in the toolbar or Ctrl/⌘+C on a selected section; paste with
  the right-click menu or Ctrl/⌘+V (below the selected one) — within the same page.
- **Undo / redo:** Ctrl/⌘+Z and Ctrl/⌘+Shift+Z — for moving sections and for what you type
  (one step per field: a pause of about a second, or moving to another field, ends a step).
- **Save:** with Wagtail's own **Save draft / Publish**. The builder works on Wagtail's own
  form, so a page saves exactly as it would without the plugin; Wagtail's auto-save (8.1+)
  and its "unsaved changes" warning see every change. A new page works the same way —
  there's nothing to save first.
- **Changes kept only when you save?** Wagtail 8.1+ **auto-saves a draft** a moment after
  each change, so what you typed is still there after a refresh. To keep changes only when
  you click Save draft / Publish — and have a refresh or leaving the page ask first — turn
  Wagtail's auto-save off in your settings: `WAGTAIL_AUTOSAVE_INTERVAL = 0`. That's a
  Wagtail setting: it applies to the whole admin (snippets too), not only the builder.
- **What next:** while saved sections still hold demo text, a bar above the page says so —
  "2 sections still have demo text" — with **Fill them in**, which opens the first one.

### Edit what a section says

- Click **✎** in the section's toolbar, double-click the section, or right-click it →
  **Edit…**. A dialog opens over the page with that section's fields — Wagtail's own form
  for it, so choosers, rich text and lists work as usual. It takes 60% of the screen's
  width (720–1100px) and at most 85% of its height; long sections scroll inside it.
  **Move it** by dragging its title bar and **resize it** from any edge or corner (down to
  420 × 300px), to see the section on the page while you edit. It stays where you put it
  until the page reloads; the ⤡ button in the title bar, or a double-click on the title
  bar, puts it back in the centre. The mouse wheel over the dimmed page scrolls the page
  behind it. Short fields sit two per row;
  rich text, text areas, lists and groups take a full row (see
  [Two-column forms](#two-column-forms)).
- Changes apply **as you type** (the canvas behind the dialog follows). Close the dialog
  with **Done**, **✕**, **Esc** or a click on the dimmed page — there's nothing to confirm
  or cancel (undo is there if you need it). The canvas then scrolls to the section and
  outlines it for a moment.
- A new section starts with demo content (see [Demo content](#4-demo-content)). Until you
  change it, the canvas marks it **"Not edited yet"**, so placeholder text isn't published
  by accident. It's filled once, when you add it — sections already on a page are never
  refilled.
- Generated demo text is neutral and says what goes where ("Section heading", "Button
  label"), so it's easy to spot. The Block library and sidebar thumbnails shorten long
  text; the canvas shows the full text, exactly as it will be saved.
- If a save is refused (a required field is empty, a value isn't valid), the editor opens
  the section with the problem, scrolled to it — or the **Page** tab, if it's a page field.

### Section settings

Sections with settings (background, anchor ID…) have two tabs in their dialog: **Content**
and **Settings**; backgrounds are colour swatches. Developers choose which fields are
settings — see [Section settings](#5-section-settings).

### The sidebar

- **Sections | Page** tabs; it always opens on **Sections**.
- **Search** looks through names and descriptions of every block.
- **All · Built-in · Your site's** pills show one kind of block at a time. Built-in blocks
  are always listed first; to work with your own blocks, click **Your site's** or fold
  *Built-in blocks* (your browser remembers it).
- **Most used first:** blocks are ordered by how many published pages use them (ties
  A–Z, unused last), groups by the total use of their blocks — on a multi-site project,
  that site's pages. `PRBLM_BUILDER_BLOCK_ORDER = "alpha"` keeps A–Z.
- **Fold** a group (or a whole kind) with the arrow next to it; your browser remembers it.
- **Page tab:** the page's own fields that aren't sections — its title, and any other
  field the Content tab had (an intro, a second StreamField…). On **Builder pages** it also
  chooses the header and footer. On your own page types it says where the header and
  footer on the canvas really come from, so nobody edits the wrong thing: **built into
  this page type** (its own code decides — change it in the page's content), **your site's
  shared header/footer** (the file name is shown for developers), a header/footer from
  **Prblm Builder → Headers / Footers** (with a link), or **none**.

### On the canvas

- **Spacing:** select a section to see its spacing as striped bands, in the colours browser
  developer tools use: its **margins** — space outside it — in orange ("Space · 112px"),
  and its **padding** — space inside its edge, before the content — in green
  ("Padding · 64px"). Where two sections meet, the larger margin is used, like on the live
  page. (Only the section's outer element is shown, not the elements inside it.)
- **Overlaps** look like the live page: a transparent header lies over the first section,
  and sections pulled over a neighbour by negative margins overlap it — see
  [Overlapping headers and sections](#overlapping-headers-and-sections).
- **Previews don't navigate:** links do nothing when clicked; script buttons (menus,
  accordions) still work.
- **Hide the sidebar** with the small **‹ Hide** button next to its tabs for a wider
  canvas; the round **›** button at the canvas's top left brings it back. Your browser
  remembers it (for every page type, the page canvas too). Drag the divider to resize the
  sidebar.
- **Comments:** Wagtail's comment **+** for a field in the sidebar or the section dialog
  is at the end of its label (inside the title field).
- **Wagtail's preview panel** works alongside — it shows the page as Wagtail renders it.
  The canvas re-fits when it (or the comments panel, or Wagtail's menu) opens or closes.
- **The page's own content** — a title, an intro or other fields the page's template
  shows above or below the sections — is on the canvas too with
  [previews from the real page](#previews-from-the-real-page), as it looks on the site and
  updated while you type in the Page tab. It's read-only there: click it to open the
  **Page** tab, where those fields are edited.
- **Light or dark:** the builder and the Block library follow your Wagtail theme (Account →
  Preferences: light, dark, or the browser's setting). The section previews always look like
  your site.

### On a phone

Below 800px wide (phones, small tablets) the editor changes its layout; nothing to set:

- The **canvas** takes the whole width and shows the page at desktop size, scaled down.
  Pinch to zoom in.
- The **sidebar** opens as a full-screen sheet: **Add section** and **Page** in the bar
  at the bottom open it on that tab (on the page canvas: **All page fields**), and so does
  the round **›** button at the canvas's top left. ✕ closes it.
- **Add a section:** select the section it should follow, then tap **Add section** and a
  block — it's added below the selected one (at the end if none is selected).
- **Tap a section** to select it: its buttons (move up, move down, edit, duplicate,
  remove) appear in the bottom bar. Tap it again to edit it. The section dialog is full
  screen; **Done** closes it.
- On the page canvas, tap a part of the page to edit it.
- Sections move with the ↑ / ↓ buttons — dragging is for a mouse.
- **Save draft / Publish** stay in Wagtail's own bar.

### Two-column forms

In the builder's section dialog, **every** block's fields are laid out in two columns, at
every level (inside groups and list items too): short fields (text, link, number,
dropdown, date, checkbox, choosers) two per row; rich text, text areas, lists, streams and
nested groups full width; a short field without a partner full width too. Nothing to set.

Elsewhere in the admin, the built-in blocks' forms (Headers, Footers, Theme, other
StreamFields) use the same layout; for your own blocks there too:
`PRBLM_BUILDER_SITE_BLOCK_COLUMNS = True`.

Image fields in these forms show a 100px-wide preview (its height follows the image,
at most 150px) and the image's title on one line — hover it for the full title.

### Pages without sections: the page canvas

Page types whose content is plain fields — an event with a date, a place and a photo, a
contact page — have no StreamField, so they get Wagtail's normal form. To show them on a
canvas too, list them:

```python
PRBLM_BUILDER_PAGE_CANVAS = ["events.EventPage", "contact.ContactPage"]
```

Their first tab (normally **Content**) then shows the **whole page**, rendered by its own
template as Wagtail's preview renders it, and updates while you type:

- **Hover** a part of the page: it's outlined with the name of the field it shows
  ("Start time").
- **Click** it: the field opens in a dialog over the page — with the other fields of its
  panel group, if it's in a `MultiFieldPanel`. **Done** (or Esc) closes it.
- Every field is also in the sidebar's **Page** list: fields that don't show on the page
  (SEO title, a form's e-mail address) and inline lists (`InlinePanel`: form fields,
  gallery items) are edited there.
- Links, buttons and forms on the canvas don't navigate or submit. **Save draft** /
  **Publish** are Wagtail's own; nothing is saved until you click them.
- If the page can't be rendered (its template raises an error), the tab shows Wagtail's
  normal form with a note naming the error.

**No template changes.** The plugin finds each field by its value in the rendered page:
text and rich text by their words (also in capitals, or cut short with `truncatewords`),
images by their file, links by their address, dates in your `DATE_FORMAT` and a few common
formats. Your site's header and footer are left out (a menu item with the page's title
isn't the title — see [`PRBLM_BUILDER_HEADER_SELECTOR`](SETTINGS.md)). Where a value can't
be found — a date in an unusual format, a value shown only after a filter changed it —
mark the place in the template, optionally:

```django
{% load prblm_builder_tags %}
{% prblm_field page "start_time" %}{{ page.start_time|date:"D j/n" }}{% endprblm_field %}
```

It renders just its content everywhere else (the live site, Wagtail's preview, other
pages in a listing).

A listed page type that **has** a StreamField keeps the builder (sections on the canvas,
the other fields in the Page tab) — and listing it also turns the builder on for a
StreamField that isn't called `body` (e.g. a small `hero` field), without changing
[`PRBLM_BUILDER_FIELD_NAMES`](SETTINGS.md).

## 2. Which blocks show up

The builder's palette and the Block library list the **top-level blocks of your page
`body` fields** — the sections an editor can actually place. Blocks used only *inside*
other blocks (links, buttons, cards…) or only in non-page StreamFields never appear.
A block also needs its own `template` to be shown (it's what the preview renders).

### Groups

The headings in the section list (*Page openers*, *Content*…) come from each block's own
`group` — a standard Wagtail block option that also groups Wagtail's own block menu.
Blocks without one are listed under **Other**:

```python
class HeroSectionHome(blocks.StructBlock):
    ...
    class Meta:
        template = "home/blocks/hero_section_home.html"
        group = "Heroes"

# or on an inline block / when listing it:
("intro", blocks.RichTextBlock(group="Text", template="blocks/intro.html"))
```

The built-in blocks come with groups; give your own blocks one to group them the same way.

### Hiding a block

To hide a block that *is* a top-level option but isn't a real section, use **one** of
these three ways. Take this page model as the example:

```python
# core/blocks.py
class LinkBlock(blocks.StructBlock):
    ...

# core/models.py
class StandardPage(Page):
    body = StreamField([
        ("hero", HeroBlock()),
        ("link", LinkBlock()),     # ← "link" is the block's NAME in the StreamField
    ])
```

**A. On the block itself (recommended).** It travels with the block, whatever it's called
or wherever it's used:

```python
class LinkBlock(blocks.StructBlock):
    ...
    class Meta:
        template = "components/link.html"
        builder = False

# or on an inline block
("note", blocks.CharBlock(template="blocks/note.html", builder=False))
```

**B. In settings, by name.** Use the name from the StreamField: the first item of each
`("name", Block())` pair.

```python
PRBLM_BUILDER_EXCLUDE_BLOCKS = ["link"]
```

**C. In settings, by class.** Use the full import path: the module the class is defined
in, plus the class name. This also hides subclasses and catches the block under any name.

```python
PRBLM_BUILDER_EXCLUDE_BLOCKS = ["core.blocks.LinkBlock"]           # class in core/blocks.py
PRBLM_BUILDER_EXCLUDE_BLOCKS = ["core.blocks.links.LinkBlock"]     # class in core/blocks/links.py
```

| ✅ Works | ❌ Doesn't work | Why |
|---|---|---|
| `["link"]` | `["LinkBlock"]` | No dot → read as a StreamField *name*; no block is named `LinkBlock` |
| `["core.blocks.LinkBlock"]` | `["blocks.LinkBlock"]` | The path must be importable from your project (`from core.blocks import LinkBlock`) |
| `["link"]` | `"link"` | Must be a list; a plain string is read letter by letter |
| `["link"]` | `["Link"]` | Names are case-sensitive |

An entry that doesn't match anything is silently ignored (so a typo never breaks the
admin) — if a block still shows up, check the entry against the table above.

### Same name, different blocks

Two page types may give the same name to different blocks — `hero_section` on the home
page and `hero_section` on a project index, each its own class. The builder's palette only
ever shows one page type's blocks, so nothing clashes there. The Block library lists
**every** page type's blocks together, so it shows both, labelled with their class:
"Hero section (HeroSectionBlock)" and "Hero section (InnerPageHeroBlock)". Each card says
which page types it **can be added on**. (The same block *class* under different names on
different page types is listed once.)

Blocks that error or show nothing with demo content are listed in a collapsed
**"Couldn't preview"** section at the bottom of the Block library, with the reason. They
stay available in the palette — hide them with one of the options above if they
aren't sections.

## 3. The Block library

**Prblm Builder → Block library** (also linked from the editor header) shows every block
with a live preview, grouped into *Built-in blocks* and *Your site's blocks*. Address:
`/admin/page-builder/demo/` (with your own admin prefix).

- **Check your setup here first:** blocks that can't be previewed are listed at the bottom
  with the reason (e.g. a required field the demo content can't fill).
- **Filter** All / Used on pages / Not used yet; each card says (top right) which
  published pages use the block — handy for spotting blocks nobody uses.
- **Can be added on:** each card lists the page types whose builder offers the block, and
  the **Can be added on** dropdown shows only one page type's blocks.
- **Page types without the builder** are listed at the bottom with the reason ("its body
  field is a rich text field, not a StreamField", "it has no StreamField"…), so it's clear
  why some pages show the canvas and others Wagtail's normal form.
- **Notes about previews** at the top: with
  [previews from the real page](#previews-from-the-real-page), page types whose page
  couldn't be rendered (their cards use the settings instead); without it, stylesheets a
  real page of yours loads that `PRBLM_BUILDER_PREVIEW_CSS` doesn't (or the other way
  round) — a sign the settings went out of step with `base.html`.
- **Where each example comes from** is written under its preview: **Example from:
  ⟨page⟩** (a link to that page's editor) when it shows real content from a published
  page; **Example written in the block's code** for a block's `preview_value`; **Built-in
  example** for the built-in blocks; or **Placeholder — publish a page that uses this block
  to show real content here.**
- **Search, kind pills, folding and order** work like the builder's sidebar.
- **On a phone** the cards show the **Mobile** preview by default; **Tablet** and
  **Desktop** render at their real width (834 / desktop px) and are scaled down to fit,
  so you see the real layout, not a squeezed one.
- **Several Wagtail Sites:** the **Preview as** tabs at the top show the previews in that
  site's styles and count only that site's pages ("All sites" counts everywhere; a dropdown
  above 5 sites). Hidden with one Site.
- `PRBLM_BUILDER_LIBRARY_SCOPE = "all"` also lists page types that don't have the
  builder; `PRBLM_BUILDER_DEMO = False` turns the library off.

The plugin's other menu items — **Theme**, **Headers**, **Footers** — come with the
[built-in blocks](#7-built-in-blocks-optional).

## 4. Demo content

A new section, the sidebar thumbnails and the Block library all show demo content, chosen
**field by field**. You can steer it with Wagtail's own block options.

### Block previews and descriptions

If your blocks use Wagtail's own block-preview options, the plugin uses
them too:

```python
("promo", PromoBlock(
    preview_value={"title": "Spring sale", "text": "20% off everything"},
    description="A coloured band with a title and short text.",
))
```

- **`preview_value`** is the first choice for the Block library, the sidebar thumbnails
  and the starting content of a newly added section. It may leave fields out — they're
  filled from the rest of the chain below. A field it *gives* is used as given, **even
  empty** (`""` / `None`): write `"suffix": ""` to keep an optional field empty. **Leave
  images out**: image IDs differ between databases, so a portable `preview_value` can't
  name one; the plugin picks a fitting image. A block that overrides
  **`get_preview_value()`** instead is used the same way.
- **`description`** shows under the block's name in the Block library and as a tooltip in
  the builder's sidebar (and is searchable). The built-in blocks have descriptions.

### Where demo content comes from

Every field of a new section (and of the previews) is filled by the first of these that
has something:

1. **The block's `preview_value`** (or its own `get_preview_value()`) — what the
   developer chose; it may be partial.
2. **Real content of the same block** — the fullest use of the same block class on a
   **published** page (the one with the most filled fields, then images, then length),
   whatever it's called on that page type. Only content someone wrote: never the plugin's
   own untouched demo sections, and from a demo section someone partly edited only the
   fields they changed (the rest are filled by the next steps). Only content that passes
   the block's validation. Fields that section left empty **stay empty** (empty is
   a valid choice for an optional field), and its images are used as they are.
   Drafts are never used — they may be unfinished or not meant to be seen yet. As soon as
   a page is published, unpublished or deleted, previews and new sections use the new best
   published content (or fall back to steps 3–4); nothing is re-read while nothing changes.
   Sections already on pages never change.
3. **The field's own `default`** (e.g. a `ChoiceBlock`'s default; a `ListBlock` with
   `default=[]` starts with no items).
4. **Generated content**, neutral and obviously placeholder:
   - text from the field's label or help text, sized to the field: "Section heading" for
     a heading, a sentence for a `TextBlock`, a short paragraph for rich text (two for
     body-like fields), within `max_length`; list items numbered ("Feature 1, 2, 3");
   - images that fit the field (by name / label / help text: `background`, `hero`,
     `banner` → a wide photo; `logo`, `icon`, `avatar` → square, SVG or transparent),
     taking turns in lists, else a labelled placeholder of the right shape;
   - links: one consistent link — the type and only its field — to a real page, else `/`.
     Works for any link block whose dropdown names its fields (the built-in one,
     wagtail-link-block…), and for link blocks without a dropdown — separate optional
     `page` / `document` / `url` / `relative`… fields of which one is filled in;
   - images: also for Wagtail's `ImageBlock` (an image with alt text — the image's own
     default alt text, else its title);
   - lists: 3 items, or `min_num` if more, never above `max_num`;
   - documents: optional ones stay empty; snippet and page choosers get an existing one
     (a list of them takes different ones — fewer items when the site has fewer, none
     when it has none);
   - tables (`TableBlock`): a small 3 × 3 table with a header row;
   - fields with a required pattern (`RegexBlock`, validators): the first of `/`, `/page/`,
     `https://example.com/`, `example`, `123`, `#section`… that passes.

Finally the whole value is checked with the block's own `clean()`; a field that fails falls
back a step. A block whose demo content still can't pass (e.g. a required snippet the site
has none of yet) is marked **"Needs your content before publishing"** in the sidebar.
You can still add it: Wagtail checks it on Save/Publish like any section, and the editor
opens it so you can fill in what's missing (on Wagtail 8.1+ a draft may leave required
fields empty).

## 5. Section settings

Some fields are about *how* a section looks rather than *what it says* — background,
anchor ID, a "compact" switch. List them in the block's `Meta.builder_settings` and the
section dialog shows them on its own **Settings** tab, next to **Content** (background
choices of light / muted / dark / brand show as colour swatches). The built-in blocks
already do this for their background and anchor ID.

```python
from prblm_builder.mixins import BuilderSettingsMixin   # optional, see below

class PromoBlock(BuilderSettingsMixin, blocks.StructBlock):
    title = blocks.CharBlock()
    text = blocks.TextBlock()
    background = blocks.ChoiceBlock(choices=[("light", "Light"), ("dark", "Dark")], default="light")
    compact = blocks.BooleanBlock(required=False)

    class Meta:
        template = "blocks/promo.html"
        builder_settings = ["background", "compact"]   # ← on the dialog's Settings tab
```

- They're ordinary fields of the block's form: they save with the page and Wagtail checks
  them like any other field.
- Adding **`BuilderSettingsMixin`** also puts those fields in Wagtail's collapsed
  **settings** area of the block's form (Wagtail 8.1 `form_layout`) wherever Wagtail shows
  that form — e.g. if the builder ever falls back to Wagtail's own StreamField editor. On
  older Wagtail the mixin does nothing.
- Changing only settings doesn't count as editing a section: it stays "Not edited yet".

## 6. Previews that match your site

Each section on the canvas (and in the Block library and thumbnails) renders in its own
small page. These options make that page behave like your real ones. For a step-by-step
walkthrough (preview template, several sites, Alpine, animations, analytics), see
[PREVIEWS.md](PREVIEWS.md).

### Sites whose header, footer or fonts live inside `base.html`

Many sites write their header and footer straight into `base.html`, inline their fonts
with `{% include %}`, and give prose blocks their column from the page template
(`<div class="container">` around the StreamField). Then the settings below
(`PRBLM_BUILDER_PREVIEW_CSS`, `_HEADER_TEMPLATE`…) can't reproduce the page on their own.
Two ways to get a canvas that matches:

| | Site code changes? | What you do |
|---|---|---|
| **[Previews from the real page](#previews-from-the-real-page)** | **None** — settings only | `PRBLM_BUILDER_PREVIEW_FROM_PAGE = True` |
| [A preview template](#your-own-preview-template) | Yes: a new template, and `{% block %}`s around the header / footer in `base.html` | see [PREVIEWS.md](PREVIEWS.md) steps 1–2 |

Start with the first; use a preview template only if you need finer control.

### Previews from the real page

```python
PRBLM_BUILDER_PREVIEW_FROM_PAGE = True
```

Previews then take what they need from your **real page**, rendered as Wagtail's preview
panel renders it — no template changes, and nothing to keep in step with `base.html`:

- the `<head>`: stylesheets, inline `<style>` (fonts included), scripts;
- the `<html>` and `<body>` attributes (classes, `x-data`, `data-theme`…);
- the elements around the StreamField (`<main><div class="container max-w-screen-md">`),
  so a section that gets its column from the page template sits in that column — per
  block type, if the template wraps some blocks differently;
- the header and footer: the page's first top-level `<header>` and last top-level
  `<footer>` (not ones inside `<main>`, an article or a section). If yours are marked up
  differently, point at them: `PRBLM_BUILDER_HEADER_SELECTOR = "#site-header"` (any CSS
  selector; `""` for none), same for `_FOOTER_SELECTOR`. A
  `prblm_builder_chrome_for_page` hook and `PRBLM_BUILDER_HEADER_TEMPLATE` /
  `_FOOTER_TEMPLATE` still win when you've set them;
- the scripts at the end of `<body>`, and inline SVG icon sprites.

Which page is rendered: the page being edited (its latest draft, once when the editor
opens — after changing its title or other Page-tab fields, reload to see them around the
sections). A new page, and the Block library, use the newest published page of that type
(the library: of the page type that uses the block most); with none published, a new
empty page of that type.

Good to know:

- **Gaps between sections** that come from the wrapper (e.g. Tailwind's `space-y-10`) aren't
  copied: each section's own margins count, as without the mode.
- **If the page can't be rendered** (its template raises an error, or needs something a
  preview doesn't have), previews use the settings below instead, and the builder's sidebar
  (above the sections) and the Block library say so, with the error. The full traceback is
  logged to the `prblm_builder` logger.
- Your page's template sees `request.is_prblm_preview` (and Wagtail's `request.is_preview`),
  so analytics can skip previews — see [PREVIEWS.md](PREVIEWS.md#keep-analytics-and-seo-tags-out-of-previews).
- Per site: `"from_page": True` (and `"header_selector"` / `"footer_selector"`) in a
  [`PRBLM_BUILDER_PREVIEW_SITES`](#several-sites) profile.
- The rendered page is kept for a few minutes and re-rendered when the page changes.
- What the page's template shows **above and below** the sections (a title, an intro…)
  is on the canvas too, read-only, and follows the Page tab while you type — see
  [On the canvas](#on-the-canvas).

### Scripts and stylesheets

`PRBLM_BUILDER_PREVIEW_CSS` / `_JS` load in **list order** — CSS in `<head>`, scripts at the
end of `<body>`. Put libraries first and your own files after them (a CSS framework listed
*after* your CSS overrides it; Alpine plugins go before Alpine itself). Entries are static
paths, full URLs, or dicts for options:

```python
PRBLM_BUILDER_PREVIEW_CSS = [
    "css/main.css",
    {"href": "https://cdn.example.com/lib.css", "integrity": "sha384-…", "crossorigin": "anonymous"},
    {"href": "css/print.css", "media": "print"},
    {"inline": ".cookie-banner{display:none}"},            # preview-only tweaks
    {"template": "fonts.css.html"},                        # CSS kept in a template
]
PRBLM_BUILDER_PREVIEW_JS = [
    {"inline": "window.siteConfig = {lang: 'en'};"},        # runs before the files below
    {"src": "js/alpine-collapse.min.js", "defer": True},
    {"src": "js/alpine.min.js", "defer": True},
    {"src": "js/app.js", "type": "module"},
    {"importmap": {"imports": {"lib": "/static/js/lib.js"}}},
]
```

Script options: `defer`, `async`, `nomodule`, `type`, `integrity`, `crossorigin`,
`referrerpolicy`. Stylesheet options: `media`, `integrity`, `crossorigin`, `rel` (+ `as`
for preloads).

**CSS kept in a template** — e.g. `@font-face` rules your `base.html` inlines with
`<style>{% include "fonts.css.html" %}</style>`, whose URLs use `{% static %}`:
`{"template": "fonts.css.html"}` renders that template (with the request, so context
processors work) and puts the result in a `<style>` in previews. A `<style>` element in the
template itself is fine. (With [previews from the real page](#previews-from-the-real-page)
you don't need this: the fonts come with the page's `<head>`.)

### Your own preview template

Your `base.html` may provide more than files: `<body>` attributes (`x-data` for Alpine,
`data-theme`), inline scripts, wrapper elements your CSS relies on. To give previews all of
it, write a small template that extends your base template and drops the section in — a
developer-only setting; editors see nothing different:

```django
{# templates/prblm_preview.html #}
{% extends "base.html" %}
{% block header %}{% endblock %}
{% block footer %}{% endblock %}
{% block content %}{{ prblm_section }}{% endblock %}
```

```python
PRBLM_BUILDER_PREVIEW_TEMPLATE = "prblm_preview.html"
```

The template gets `page` (the page being edited, when there is one), `request` and
`prblm_preview` (always `True`). The canvas measures only the section, so padding or
wrappers around it in your template don't add space. With a preview template, `PRBLM_BUILDER_PREVIEW_CSS` / `_JS` / `_BODY_CLASS` aren't
needed for previews (Builder pages still use them for your header/footer and blocks).

### Several sites

A project with several Wagtail sites (each with its own CSS build, fonts, header) sets what
differs per site, by the Site's hostname; anything not set comes from the settings above:

```python
PRBLM_BUILDER_PREVIEW_SITES = {
    "shop.example.com": {
        "css": ["shop/css/main.css"],
        "js": ["shop/js/app.js"],
        "body_class": "font-shop",
        "header_template": "shop/header.html",
        "footer_template": "shop/footer.html",
        "template": "shop/prblm_preview.html",
    },
}
```

A profile can also set `body_attrs` / `html_attrs` (see below).

**Matching.** A key matches a Site by, in this order: `"hostname:port"`, `"hostname"`, the
Site's **name** (Settings → Sites), then a **wildcard** on the hostname (`"landing.*"`,
`"*.example.com"`). Site names and wildcards work on every environment without listing
each hostname:

```python
PRBLM_BUILDER_PREVIEW_SITES = {
    "Main": {...},                 # the Site named "Main", on any server
    "landing.*": {...},            # landing.localhost, landing.example.com, …
}
```

The canvas uses the edited page's site (for a new page, its parent's). The Block library
gets a **Site** switcher; a site no key matches is marked "uses the default preview
settings" there, and the server log warns once.

### `<html>` and `<body>` attributes

Sections that rely on state on `<body>` (Alpine's `x-data`, `data-theme`, `dir`) need it in
previews too. A preview template keeps your real `<body>`; without one, set:

```python
PRBLM_BUILDER_PREVIEW_BODY_ATTRS = {"x-data": "{ showModal: false }"}
PRBLM_BUILDER_PREVIEW_HTML_ATTRS = {"data-theme": "light"}
# or "body_attrs" / "html_attrs" in a PRBLM_BUILDER_PREVIEW_SITES profile
```

A `class` in `body_attrs` joins `PRBLM_BUILDER_PREVIEW_BODY_CLASS`. They also go on published
Builder pages that show your header / footer or contain your own blocks. With a preview
template they're ignored.

### Animations and scroll effects

Previews are still pictures, and scroll-triggered effects often never fire in them (the
frame is scaled, not scrolled). Every preview has `class="prblm-canvas"` on `<html>` (also
with a preview template), and `PRBLM_BUILDER_REDUCE_MOTION = True` (default) makes CSS
animations and transitions finish instantly. Elements hidden until a script adds a class
(scroll-reveal, AOS, Alpine `x-intersect`) need one rule from you:

```css
.prblm-canvas .reveal, .prblm-canvas [data-aos] { opacity: 1 !important; transform: none !important; }
```

### Overlapping headers and sections

Two common designs draw one part of the page over another:

- a **transparent header** (`position: fixed` or `absolute`, no background) over a dark
  hero, often turning solid only after scrolling;
- a section **pulled over its neighbour** by a negative margin — a white box floating over
  the end of the hero, or a card hanging into the next section.

The canvas shows both like the live page at the top of the screen
(`PRBLM_BUILDER_CANVAS_OVERLAP = True`, the default): a header with no background of its
own lies over the first section, and a section reaching over a neighbour covers it, with
the neighbour showing through around it. Parts drawn outside a section are never cut off.

If the canvas guesses your header wrong — e.g. it should show solid — make it solid in
previews with one rule: `.prblm-canvas .site-header{background:#123}`. To stack everything
instead (header in its own strip, overlapping sections one under the other), set
`PRBLM_BUILDER_CANVAS_OVERLAP = False`, or `"canvas_overlap": False` for one site.

### Gaps between sections

On a page, the bottom margin of one section and the top margin of the next merge (the gap
is the larger of the two). The canvas does the same — also between the header and the first
section — unless your preview template puts sections in a flex or grid container, where
margins don't merge on the live page either.

### `vh` heights and fixed headers

- Sections sized in `vh` render against a screen `PRBLM_BUILDER_CANVAS_HEIGHT` tall (900px
  by default), so `min-h-[70vh]` is 630px on the canvas, as on a typical screen.
- A site header with `position: fixed` is measured at its real height above the canvas.
  On a published **Builder page** showing your site's own header, the sections start below
  it: the page measures a fixed header and pads the sections by its height. Set
  `--prblm-header-offset` (e.g. `:root{--prblm-header-offset:128px}`) to choose it yourself.
- A header or footer that renders nothing takes no space on the canvas.
- A transparent fixed header lies over the first section, as on the page — see
  [Overlapping headers and sections](#overlapping-headers-and-sections).

### Choosing the header/footer per page type in code

The `prblm_builder_chrome_for_page` hook decides which header/footer HTML the canvas shows
for a page (the built-in Builder page uses it). Return a string — `""` means "no header" —
or `None` to leave it to the settings:

```python
# yourapp/wagtail_hooks.py
from django.template.loader import render_to_string
from wagtail import hooks

@hooks.register("prblm_builder_chrome_for_page")
def landing_page_header(kind, request, page, model):
    if (model or type(page)).__name__ != "LandingPage":
        return None                                   # not mine
    if kind == "header":
        return render_to_string("landing/header.html", {"page": page}, request=request)
    return ""                                         # no footer on landing pages
```

The builder's **Page** tab tells editors that this page type sets its header in code. If
what your hook returns is the site's **shared** header/footer (the same template other
pages use), say so, and the note tells editors it's the site's shared header, naming the
template for developers:

```python
from prblm_builder.chrome import Shared

    return Shared(render_to_string("includes/header.html", {"page": page}, request=request),
                  template="includes/header.html")
```

## 7. Built-in blocks (optional)

A separate app inside the package adds 21 ready-made sections. Everything they need —
CSS, a few lines of JavaScript, icons, image placeholders — ships with the plugin, so your
site needs no extra CSS, JS, Node or Tailwind. Every block starts **pre-filled with
explanatory example content** ("Your main headline — say what you do in a few words"), so
it's clear what goes where.

### Enable

```python
INSTALLED_APPS = [
    "prblm_builder",
    "prblm_builder.blocks",          # the built-in blocks
    "wagtail.contrib.settings",      # needed for the Theme
    # …
]
```

```bash
python manage.py migrate
```

Then use the blocks in one (or both) of these ways.

**1. The ready-made "Builder page" (no code).** In the admin, *Add child page* → **Builder
page**. It has all 21 blocks and the builder, and renders as a complete page: a header,
your sections, a footer (each page chooses which — see
[Headers & footers](#headers--footers)). To render it inside your own site layout instead,
create a template at `prblm_builder/blocks/builder_page.html` in your templates folder.
To hide the page type from *Add page*: `PRBLM_BUILDER_PAGE_TYPE = False`.

> **Builder page only offered at the very top (next to Home)?** Your home page type
> limits which pages can go under it (a `subpage_types` list in its code). Allow Builder
> pages there with a setting — no code change:
>
> ```python
> PRBLM_BUILDER_PAGE_PARENTS = ["home.HomePage"]   # "app_label.ModelName", one or more
> ```

**Your own blocks on the Builder page.** List them in a setting — they appear in the
Builder page's palette under *Your site's blocks*, and no migration is needed:

```python
PRBLM_BUILDER_PAGE_EXTRA_BLOCKS = [
    ("quote_card", "core.blocks.QuoteCardBlock"),   # ("name", "dotted path to the block")
]
# or a function that returns [(name, block), …]:
# PRBLM_BUILDER_PAGE_EXTRA_BLOCKS = "core.blocks.builder_page_blocks"
```

Names must not clash with the built-in ones (`hero`, `faq`, …) — you'll get a clear error
at startup if they do, or if a path can't be imported. The name can differ from the one
your other page types use (`hero_home` here, `hero_section_home` on your HomePage): the
plugin recognises the same block by its **class**, so it uses the same real content for
its demo and thumbnail, and the Block library lists it once.

To offer **all** your blocks, point the setting at a function:

```python
# settings
PRBLM_BUILDER_PAGE_EXTRA_BLOCKS = "home.blocks.builder_page_blocks"

# home/blocks.py (after your block classes)
def builder_page_blocks():
    return [
        ("hero_home", HeroSectionHome()),
        ("level_icons", LevelIconsSection()),
        # …
    ]
```

A Builder page that contains your own blocks (or shows your site's own header/footer)
loads your `PRBLM_BUILDER_PREVIEW_CSS` / `_JS`, so they look as on the rest of your site.

**2. In your own page models**, next to your own blocks:

```python
from prblm_builder.blocks import builder_blocks

class LandingPage(Page):
    body = StreamField(
        builder_blocks() + [("my_block", MyBlock())],
        blank=True,
    )
```

Already have a list of blocks? Add the built-in ones to it:

```python
all_blocks = [
    ("hero_section_home", HeroSectionHome()),
    ("description_section", DescriptionSection()),
] + builder_blocks(only=["faq", "pricing"])          # or builder_blocks() for all 21

class HomePage(Page):
    body = StreamField(all_blocks, blank=True)
```

then run `python manage.py makemigrations` and `migrate` (Wagtail records the allowed
blocks in your app's migrations — that's why this step can't be automatic).
`builder_blocks(exclude=["hero"])` leaves blocks out (e.g. if you already have your own
`hero`); `builder_blocks(only=["faq", "pricing"])` picks just some. An unknown name
raises an error listing the available ones. It needs `"prblm_builder.blocks"` in
`INSTALLED_APPS`.

**Style them on your live pages:** your own page templates don't load the built-in blocks'
CSS by themselves. Add it once to your `base.html`, after your own CSS:

```django
{% load static prblm_blocks %}
<link rel="stylesheet" href="{% static 'css/main.css' %}">
{% prblm_assets %}
```

(The canvas and the Builder page do this automatically.)

### The blocks

Every section has a **background** choice (Light, Muted, Dark, Brand colour — all from
the Theme) and an optional **anchor ID**, so menus and buttons can link to `#pricing`
etc.

**Links** (buttons, menus, cards…) have a **Label**, a **Link to** choice and only the field
that choice needs: **Page on this site**, **Web address** (`https://…` or `/path/`),
**Section on this page** (an anchor ID like `pricing`), **Document**, **Email address** or
**Phone number**. Clear the label to hide a link.

| Block | Name | What it's for |
|---|---|---|
| Header | `header` | Logo or site name, menu with one-level dropdowns, button; mobile menu; optional sticky |
| Footer | `footer` | Logo, short description, link columns, social links, © year added automatically |
| Hero | `hero` | Big page opener: headline, text, two buttons, image beside or behind the text |
| Page banner | `page_banner` | Title strip for inner pages, with optional breadcrumbs |
| Text | `text` | Formatted long text in a readable column |
| Text + image | `text_image` | Text beside an image, image on the left or right |
| Features | `features` | Grid of benefits with icons (2/3/4 columns) |
| Cards | `cards` | Image + title + text + link cards for services, projects or articles |
| Steps | `steps` | Numbered process ("1. … 2. … 3. …") |
| Quote | `quote` | One large highlighted quote |
| Testimonials | `testimonials` | Customer quotes with name, role and optional photo |
| Logo strip | `logo_strip` | Client/partner logos (or names), optional greyscale |
| Stats | `stats` | Big numbers with labels |
| Call to action | `call_to_action` | Coloured band with a headline and buttons |
| FAQ | `faq` | Questions that expand on click (works without JavaScript) |
| Pricing | `pricing` | Plan columns with features and a highlighted plan |
| Gallery | `gallery` | Image grid with captions |
| Video | `video` | YouTube or Vimeo embed (privacy-friendly; built from the link, no API call) |
| Team | `team` | People with photo, name, role, short bio |
| Contact info | `contact_info` | Address, email, phone, opening hours, map link |
| Divider | `divider` | A line or empty space |

Image fields left empty show a neutral placeholder labelled with its purpose and size
("Hero image · 1200×900") — nothing is added to your image library. Icons come from a
built-in set of ~50 line icons, picked from a dropdown.

### Reusing the link block

Your own blocks can use the built-in link block (Label → *Link to* → the one field that
type needs): `from prblm_builder.blocks import LinkBlock`, then `link = LinkBlock()` in
your StructBlock and `{{ value.link.href }}` in its template. Full example:
[docs/EXAMPLES.md — Reuse the built-in link block](https://github.com/prblmcodes/prblm-builder/blob/main/docs/EXAMPLES.md#5-reuse-the-built-in-link-block).

### Styles stay separate

The built-in blocks' CSS only styles the blocks, and the blocks are shielded from your
site's global CSS (Tailwind's reset, `p`/`ul`/`a`/`header` rules…), so they look the same on
any site. Builder pages load your site's CSS/JS only when they show your site's header or
footer or contain your own blocks. Details:
[docs/EXAMPLES.md — Header and footer](https://github.com/prblmcodes/prblm-builder/blob/main/docs/EXAMPLES.md#8-header-and-footer-in-your-base-template).

### Theme

**Prblm Builder → Theme** sets, per site: brand colour (and text on it), text colours,
the three background colours, fonts and corner roundness / content width. It restyles
every built-in block at once. Font fields are left empty by default, which means "use
my site's font"; enter a CSS font list (e.g. `Inter, sans-serif`) to override — the font
itself must already be loaded by your site.

The Theme only affects the built-in blocks, never your own blocks or the rest of your
site. Developers can also override the CSS variables (`--pbk-c-brand`, `--pbk-radius`, …)
in their own CSS, or override any block template by placing a file with the same path
(e.g. `prblm_builder/blocks/hero.html`) in their templates folder.

### Headers & footers

**Prblm Builder → Headers** and **Prblm Builder → Footers** are lists: create as many as
you like (e.g. "Main header", "Campaign header"), click one to edit it. **Adding** one first
shows its **designs** — pick one from the previews and the form opens with that design's
example content:

| | Designs |
|---|---|
| **Header** | **Classic** (logo left, menu and button right — the default), **Centred** (logo in the middle, the menu in a row below it, the button on the right; Classic on phones), **Minimal** (logo and button, the menu behind a menu button on every screen) |
| **Footer** | **Columns** (description, link columns, social links — the default), **Simple** (one compact row: logo, links, social icons), **Centred** (logo, description, links and social icons stacked in the middle) |

Every design uses the same content, so switching keeps what you typed: change it later
with the block's **Design** field (in its settings). The builder's list and the Block
library show each design as its own entry ("Header — Centred"…); Headers and Footers
saved before 2.2 are Classic / Columns.

Tick **Use as site default** on the one most pages should use — only one header and one
footer can be the default.

#### Editing a header or footer

The form has a **live preview** at the top: the header or footer as your site shows it,
with your Theme.

- It **updates while you type** (and when you change the design or add, move or remove
  a menu link or column) — nothing is saved until you click **Save**.
- **Desktop / Tablet / Phone** show it at 1280, 834 or 390px wide, scaled to fit — on
  Phone the header collapses to its menu button, which you can open and close.
- It **stays in view** below Wagtail's top bar while you scroll to the fields further
  down (never taller than 42% of the window; a tall one scrolls inside).
- **Click a text** in it — a menu link, the button, the site name — to jump to its field
  (closed blocks around it open). Links in the preview don't navigate.

How: the form's unsaved fields are sent to the plugin, which renders them exactly as the
live site does and shows the result in a frame — the same technique as the builder's
section previews.

#### Your site's own header and footer

A site that already has its header / footer in a template can use it as a Header /
Footer instead of rebuilding it. Register the templates (one, or several by name):

```python
PRBLM_BUILDER_HEADER_TEMPLATE = {"Main": "components/header.html",
                                 "Campaign": "components/header_campaign.html"}
PRBLM_BUILDER_FOOTER_TEMPLATE = "components/footer.html"      # one is fine too
```

The Add gallery then also has **Your site's header: Main**, **…: Campaign** cards. Such a
Header has a name, **Use as site default** and the template to show — no content fields:
its content is in the template file, changed in code. Like any Header it can be the site
default or chosen by name on Builder pages and in `{% prblm_header "Campaign header" %}`.
The canvas of your own page types shows the template the site-default Header shows
(else the first one); the live page shows whatever its template includes — use
`{% prblm_header %}` there to follow the site default.

Only templates listed in these settings are ever shown — a stored choice or a preview
link naming any other file is ignored — so nobody can make the admin render an arbitrary
template.

#### Which one shows where

| Where | Header / footer shown |
|---|---|
| **Builder page** | Its own choice, in the builder's sidebar → **Page** tab (one dropdown each): **Site default**, any header/footer by name, **My site's own** (your `PRBLM_BUILDER_HEADER_TEMPLATE` / `_FOOTER_TEMPLATE`, shown only when set — one entry per template when there are several), or **None**. The canvas shows your choice right away. |
| **The canvas of your other page types** | Your `PRBLM_BUILDER_HEADER/FOOTER_TEMPLATE` if set (with several: the one the site-default Header shows, else the first), otherwise the site default, otherwise nothing. |
| **Your own templates** (optional) | Wherever you add the tags below. |

```django
{% load prblm_blocks %}
{% prblm_header %}                    {# the site default (on a Builder page: its choice) #}
…
{% prblm_footer %}
{% prblm_header "Campaign header" %}  {# a specific one, by name #}
```

Each tag renders nothing if there's no matching header/footer, so they're safe to add.
Headers and footers are shared by all sites in a multi-site setup.

They're stored as Wagtail *snippets*, so Wagtail's own **Snippets** menu also appears and
lists them — editing them there is the same.

### Rules that keep your content safe

Block **names** (`hero`, `faq`, …), their **fields** and the block **class paths** are
stored in your pages and migrations. They won't be renamed in future versions — new
fields and blocks may be added.

## 8. A complete setup for an existing site

What a typical site with its own blocks, header/footer and CSS needs. Each step is
optional unless you use that feature.

```python
# settings (the file with INSTALLED_APPS)
INSTALLED_APPS = [
    "prblm_builder",
    "prblm_builder.blocks",          # 1. built-in blocks, Builder page, Theme, Headers/Footers
    "wagtail.contrib.settings",      #    … needed by the built-in blocks (Theme)
    # … your apps, wagtail apps …
]

# PRBLM_BUILDER_PREVIEW_FROM_PAGE = True             # 2. previews from your real page —
#                                                     #    or set 2–3 by hand:
PRBLM_BUILDER_PREVIEW_CSS = ["css/main.css"]          # 2. your compiled CSS (static path)
PRBLM_BUILDER_PREVIEW_JS = ["js/core.js"]             #    scripts your blocks/header need
# PRBLM_BUILDER_PREVIEW_BODY_CLASS = "…"              #    only if your <body> has classes

PRBLM_BUILDER_HEADER_TEMPLATE = "components/header.html"   # 3. your header/footer on the canvas
PRBLM_BUILDER_FOOTER_TEMPLATE = "components/footer.html"   #    (+ "My site's own" on Builder pages)

PRBLM_BUILDER_PAGE_PARENTS = ["home.HomePage"]        # 4. allow Builder pages under Home
PRBLM_BUILDER_PAGE_EXTRA_BLOCKS = [                   # 5. your blocks on the Builder page
    ("hero_home", "home.blocks.HeroSectionHome"),
]
# PRBLM_BUILDER_SITE_BLOCK_COLUMNS = True             # 6. two-column forms for your blocks too
# PRBLM_BUILDER_PREVIEW_TEMPLATE = "prblm_preview.html"  # 7. previews inside your base.html
# PRBLM_BUILDER_PREVIEW_SITES = {…}                   # 8. several sites: CSS/header per site
# PRBLM_BUILDER_PREVIEW_BODY_ATTRS = {"x-data": "…"}  # 9. Alpine state on <body> (no template)
```

Then:

1. `python manage.py migrate` (the plugin's small demo-content table, plus the Builder
   page, Theme, Headers and Footers tables).
2. **Built-in blocks in your own page types** (optional): add `builder_blocks()` to their
   StreamField, run `makemigrations` + `migrate`, and add `{% prblm_assets %}` to your
   `base.html` so they're styled on the live site — see
   [Built-in blocks → Enable](#enable), way 2.
3. Restart the server, open a page in the editor: the builder is its first tab (**Content**).
4. Open **Prblm Builder → Block library** to check every block previews correctly. Blocks
   that can't be previewed are listed at the bottom with the reason.

Good to know:

- Paths in `PRBLM_BUILDER_PREVIEW_CSS` / `_JS` are what you'd write in `{% static '…' %}`.
  They're linked as `/static/…`, so they load in the canvas, Wagtail's preview panel and on
  Builder pages whatever host name your Wagtail **Site** record has.
- **Your blocks need a `template`** to appear in the palette and Block library.
- **Demo content** for a new section is chosen field by field: the block's
  `preview_value` (it may leave fields out), real content of the same block on a published
  page, the field's default, then neutral placeholder text ("Section heading"). See
  [Where demo content comes from](#where-demo-content-comes-from).
- **Third-party blocks work too** (e.g. [wagtail-link-block](https://pypi.org/project/wagtail-link-block/)):
  demo content is checked against each block's own validation, so new sections always save.
- **Sections using `vh` heights** (`min-h-[70vh]`, `h-screen`) render as on a 900px-tall
  screen (`PRBLM_BUILDER_CANVAS_HEIGHT`). **A fixed site header** is measured on the canvas,
  and Builder pages leave room for it. **Alpine / inline scripts / `<body>` attributes** from
  your `base.html`: use a [preview template](#your-own-preview-template). Step-by-step
  guide: [PREVIEWS.md](PREVIEWS.md).

## 9. How it works

- **Edits the draft.** The builder is part of Wagtail's editor, so it shows and builds on
  the page's latest draft (revision), not only what's published.
- **No block list.** It asks each page model's StreamField which blocks it allows
  (`PRBLM_BUILDER_FIELD_NAMES`, default `body`). Models, templates and static files are
  found the normal Django/Wagtail way, so no paths need configuring.
- **Auto-attach.** On startup it puts the builder in each enabled page model's editor — in
  the tab that holds the StreamField (normally *Content*), which becomes the first tab; the
  tab's other fields move to the builder's **Page** tab — and wraps its form, so your
  models need no code changes. A page type that inherits from another enabled page type
  gets its own editor, with its own fields. Anything that fails (a page type, a hook, a
  preview) is logged to the `prblm_builder` logger.
- **Wagtail's own form.** The canvas drives Wagtail's StreamField editor (the same
  JavaScript as without the plugin): adding, moving, duplicating and deleting sections
  happen there, and the section dialog *is* that form, one section at a time. Save/Publish save it as Wagtail always does. If the builder can't connect to it
  (an unknown future Wagtail), it says so and shows Wagtail's own StreamField editor.
- **Remembers its own demo content.** Each section it fills is recorded (a small table)
  with a fingerprint of its content, field by field: until someone changes it, it shows
  "Not edited yet" and it's never borrowed as "real content" for other demos — and once
  someone changes part of it, only the fields they changed are borrowed. When a page is deleted, the
  records of its sections go too (unless another page — e.g. a copy — still has them);
  `python manage.py prblm_builder_cleanup` clears any leftovers (`--dry-run` to see how
  many).
- **Demo content, field by field** — see [Where demo content comes from](#where-demo-content-comes-from).
  Blocks are matched by class, so a block reused under another name shares its content.
  Long text is shortened in the Block library and sidebar thumbnails only — the canvas
  shows what will be saved.
- **Scaled previews.** Each section renders in its own iframe at desktop width
  (`PRBLM_BUILDER_CANVAS_WIDTH`) and a screen height of `PRBLM_BUILDER_CANVAS_HEIGHT`, and is
  scaled down to fit, so you see the desktop layout even in a narrow editor column.

## 10. What the plugin adds to your admin

- The builder, in the first tab (normally **Content**) of the editor of every enabled page
  type, and a **Block library** button in its header.
- A **Prblm Builder** section in the admin sidebar (Block library; with the built-in
  blocks app also Theme, Headers, Footers). The plugin's version (e.g. "prblm-builder v2.2.0")
  is at the foot of its menu — mention it when reporting a problem. Its name comes from
  `PRBLM_BUILDER_MENU_LABEL` (e.g. `PRBLM_BUILDER_MENU_LABEL = "Page builder"`).
- With the built-in blocks app: a **Snippets** menu (Headers and Footers are snippets), a
  **Builder page** type in *Add page*, and the **Theme** settings.
- On page types listed in `PRBLM_BUILDER_PAGE_CANVAS` without a StreamField: the
  [page canvas](#pages-without-sections-the-page-canvas) in their editor's first tab.
- On page types **without** the builder: a short note at the top of their editor's first tab
  ("This page type has no sections, so it uses Wagtail's normal form", with the reason for
  developers).
- A **Builder placeholders** image collection, only when demo content needs an image and no
  library image fits (`PRBLM_BUILDER_PLACEHOLDER_IMAGES = False` to never create it).
- If your blocks have a `group`, Wagtail's own "Add block" menu is grouped the same way
  (that's Wagtail using the same option).

## 11. Uninstalling

1. **Your own models using `builder_blocks()`** (built-in blocks in your page types): remove
   them from the StreamField, then `python manage.py makemigrations` and `migrate`. Content
   stored in those blocks is dropped from the field (keep a database backup if you want it).
   Old migrations of your app still import `prblm_builder.blocks…` — keep the package
   installed until you've squashed or edited those migrations, or Django can't load them.
2. **Builder pages**: delete them (or move their content to your own page types) first.
3. Remove the tables: `python manage.py migrate prblm_builder_blocks zero` and
   `python manage.py migrate prblm_builder zero`.
4. Remove `"prblm_builder"` / `"prblm_builder.blocks"` from `INSTALLED_APPS`, every
   `PRBLM_BUILDER_*` setting, and the template tags you added (`{% prblm_assets %}`,
   `{% prblm_header %}`, `{% prblm_footer %}`, `{% load prblm_blocks %}`).
5. `pip uninstall prblm-builder`. Your page content in your own blocks is untouched — the
   plugin only arranged it.
