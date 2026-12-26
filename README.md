# prblm-builder

A visual drag-and-drop **page builder** for Wagtail. It turns the page editor's
**Content** tab into a canvas: build a page by dragging your site's own StreamField blocks
onto it, reorder, duplicate and delete sections, and edit a section's words and images
right there — the canvas shows the result as you type, at desktop size. Everything saves
with Wagtail's own **Save draft / Publish**.

- **Works on phones too:** the sidebar becomes a full-screen sheet, sections move with
  buttons, and the section dialog fills the screen.
- **Works with the blocks you already have** — it finds them itself; no block list to keep.
- **Attaches itself** to every page type with a `body` StreamField; no model changes.
  Page types without sections (events, contact pages) can opt in to a canvas too: the
  whole page, click a part to edit it.
- **Optional extras:** 21 ready-made section blocks (hero, features, pricing, FAQ…), a
  ready-made **Builder page** type, a **Theme** and reusable **Headers & Footers** (3
  designs each, a live preview while you edit them, or your site's own header / footer
  templates) — all self-contained, no Node or Tailwind needed.

## Requirements

- **Wagtail 7.0 or newer (below 9)** — the only requirement; it brings a matching Django
  (5.2+). Tested on Wagtail 7.0 LTS and the latest 8.x.
- Python 3.12+

## Quick start

About ten minutes, on any Wagtail site.

**1. Install** it in your project's virtual environment:

```bash
pip install "prblm-builder @ git+https://github.com/prblmcodes/prblm-builder.git@v2.2.0"
```

No GitHub account or key needed: the repository is public.

```bash
# check it installed:
python -c "import prblm_builder; print(prblm_builder.__version__)"
```

Or download the wheel attached to the [GitHub release](https://github.com/prblmcodes/prblm-builder/releases)
and `pip install prblm_builder-2.2.0-py3-none-any.whl`. To keep it installed, put the same
`prblm-builder @ git+…@v2.2.0` line in `requirements.txt`.

**2. Add it to `INSTALLED_APPS`** (your settings file, e.g. `<project>/settings/base.py`):

```python
INSTALLED_APPS = [
    "prblm_builder",
    # … your apps, wagtail apps …
]
```

No URL changes needed — its admin pages register themselves through Wagtail hooks.

**3. Create its table:**

```bash
python manage.py migrate
```

**4. Make previews look like your site.** The simplest way, with no change to your
templates: let previews take your fonts, CSS, scripts, page column, header and footer from
your real rendered page:

```python
PRBLM_BUILDER_PREVIEW_FROM_PAGE = True
```

Or set them by hand — your compiled CSS, and your header and footer as their own template
files (paths as you'd write them in `{% static '…' %}` and `{% include '…' %}`):

```python
PRBLM_BUILDER_PREVIEW_CSS = ["css/main.css"]                # core/static/css/main.css
PRBLM_BUILDER_HEADER_TEMPLATE = "components/header.html"    # optional
PRBLM_BUILDER_FOOTER_TEMPLATE = "components/footer.html"    # optional
```

Settings are enough either way. Only the [preview template](https://github.com/prblmcodes/prblm-builder/blob/main/docs/GUIDE.md#your-own-preview-template)
route (finer control, [PREVIEWS.md](https://github.com/prblmcodes/prblm-builder/blob/main/docs/PREVIEWS.md))
asks you to change your templates. Header, footer or fonts written into `base.html`? See
[this part of the guide](https://github.com/prblmcodes/prblm-builder/blob/main/docs/GUIDE.md#sites-whose-header-footer-or-fonts-live-inside-basehtml).

**5. Try it:** restart the server and open any page in the Wagtail editor — the
**Content** tab is the builder. Then open **Prblm Builder → Block library** in the admin sidebar: it shows
every block with a preview, and lists any block that can't be previewed with the reason.

In production, run `python manage.py collectstatic` as usual.

**No builder?** Your StreamField isn't called `body`: set
`PRBLM_BUILDER_FIELD_NAMES = ["content"]` (your field's name). **A block is missing?** It
needs its own `template`. More in [Troubleshooting](https://github.com/prblmcodes/prblm-builder/blob/main/docs/TROUBLESHOOTING.md).

## Next steps

Pick what you need — each links to its part of the [Feature guide](https://github.com/prblmcodes/prblm-builder/blob/main/docs/GUIDE.md).

| I want to… | Go to |
|---|---|
| Learn the builder (adding, moving, editing, copy & paste, the sidebar) | [Using the builder](https://github.com/prblmcodes/prblm-builder/blob/main/docs/GUIDE.md#1-using-the-builder) |
| Group my blocks, or hide some from the builder | [Which blocks show up](https://github.com/prblmcodes/prblm-builder/blob/main/docs/GUIDE.md#2-which-blocks-show-up) |
| Control the demo content new sections start with | [Demo content](https://github.com/prblmcodes/prblm-builder/blob/main/docs/GUIDE.md#4-demo-content) |
| Put a section's background / anchor on its own "Settings" tab | [Section settings](https://github.com/prblmcodes/prblm-builder/blob/main/docs/GUIDE.md#5-section-settings) |
| Make previews match my site exactly (fonts, Alpine, several sites) | [Previews](https://github.com/prblmcodes/prblm-builder/blob/main/docs/GUIDE.md#6-previews-that-match-your-site), step by step: [PREVIEWS.md](https://github.com/prblmcodes/prblm-builder/blob/main/docs/PREVIEWS.md) |
| Add ready-made sections, a Builder page, a Theme, Headers & Footers | [Built-in blocks](https://github.com/prblmcodes/prblm-builder/blob/main/docs/GUIDE.md#7-built-in-blocks-optional) |
| See a full setup for an existing site | [A complete setup](https://github.com/prblmcodes/prblm-builder/blob/main/docs/GUIDE.md#8-a-complete-setup-for-an-existing-site) |
| Copy working code for a feature | [EXAMPLES.md](https://github.com/prblmcodes/prblm-builder/blob/main/docs/EXAMPLES.md) |
| Look up a setting | [SETTINGS.md](https://github.com/prblmcodes/prblm-builder/blob/main/docs/SETTINGS.md) |

## Installing on servers

Pin a release so every server installs the same version:

- **From the git tag** — the server needs to reach github.com:

  ```text
  prblm-builder @ git+https://github.com/prblmcodes/prblm-builder.git@v2.2.0
  ```

- **From the release wheel** — every GitHub release has the wheel attached. Keep it in your
  project (e.g. `deploy/wheels/`); no GitHub access needed on the server:

  ```text
  prblm-builder @ file:./deploy/wheels/prblm_builder-2.2.0-py3-none-any.whl
  ```

  or `pip install --no-index --find-links deploy/wheels prblm-builder==2.2.0`.

After each upgrade run `python manage.py migrate` and `collectstatic`.

## Upgrading

Change the version (e.g. `@v2.1.0` → `@v2.2.0`), reinstall, `migrate`, restart. If pip says the
version is already installed, add `--force-reinstall --no-deps`. Every release within a
major version is a drop-in upgrade — see [what stays stable](https://github.com/prblmcodes/prblm-builder/blob/main/docs/UPGRADING.md#versions-and-compatibility).
Coming from 1.x? 2.0 merges the Layout and Content tabs into one editor — no code changes
needed, but tell your editors (see [1.x → 2.0](https://github.com/prblmcodes/prblm-builder/blob/main/docs/UPGRADING.md#notes-per-version)).
Notes for each version:
[UPGRADING.md](https://github.com/prblmcodes/prblm-builder/blob/main/docs/UPGRADING.md); what changed:
[CHANGELOG.md](https://github.com/prblmcodes/prblm-builder/blob/main/CHANGELOG.md).

## Documentation

| | |
|---|---|
| [Feature guide](https://github.com/prblmcodes/prblm-builder/blob/main/docs/GUIDE.md) | Every feature, one at a time |
| [Previews step by step](https://github.com/prblmcodes/prblm-builder/blob/main/docs/PREVIEWS.md) | Make the canvas match your site |
| [Examples](https://github.com/prblmcodes/prblm-builder/blob/main/docs/EXAMPLES.md) | Copy-paste models and blocks (checked by the tests) |
| [Settings](https://github.com/prblmcodes/prblm-builder/blob/main/docs/SETTINGS.md) | Every `PRBLM_BUILDER_*` setting |
| [Troubleshooting](https://github.com/prblmcodes/prblm-builder/blob/main/docs/TROUBLESHOOTING.md) | Symptoms and fixes, by topic |
| [Upgrading](https://github.com/prblmcodes/prblm-builder/blob/main/docs/UPGRADING.md) | Notes per version |
| [Changelog](https://github.com/prblmcodes/prblm-builder/blob/main/CHANGELOG.md) | What changed in each release |
| [Development](https://github.com/prblmcodes/prblm-builder/blob/main/docs/DEVELOPMENT.md) | Project structure, running the tests, releasing |

## License

MIT — see [LICENSE](https://github.com/prblmcodes/prblm-builder/blob/main/LICENSE).
