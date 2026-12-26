# Development

## Project structure

```
prblm_builder/                  the installable Django app
  apps.py                       on startup → integration.autoenable()
  integration.py                puts the builder in the Content tab of every enabled page model
  panels.py                     LayoutBuilderPanel — the builder: canvas + the tab's other panels
  forms.py                      LayoutBuilderForm — on save, records which sections hold demo content
  registry.py                   finds page models + blocks; palette/library lists (one entry per block
                                class); page types without the builder; hiding rules
  demo.py                       demo content, field by field (preview_value → real → default → generated)
  cleanup.py                    removes demo-content records of deleted pages' sections
  management/commands/          prblm_builder_cleanup (leftover demo-content records)
  previews.py                   preview HTML frame, asset tags, trimming, "Not edited yet"
  sites.py                      per-site preview settings (PRBLM_BUILDER_PREVIEW_SITES)
  pageshell.py                  previews from the real rendered page (PRBLM_BUILDER_PREVIEW_FROM_PAGE)
  pagecanvas.py                 the page canvas (PRBLM_BUILDER_PAGE_CANVAS): which element shows which field
  compat.py                     imports that differ between Wagtail versions (7.0 – 8.x)
  models.py, migrations/        SeededSection — sections the plugin filled with demo content
  views.py                      builder_context (the panel), new_section, preview, demo (Block library)
  wagtail_hooks.py              admin URLs + the "Prblm Builder" sidebar section
  settings.py                   reads every PRBLM_BUILDER_* setting (with defaults)
  assets.py                     the installed version (stamped on the plugin's CSS/JS URLs)
  checks.py                     startup warnings (e.g. removed settings)
  mixins.py                     BuilderSettingsMixin (section settings → Wagtail's settings area)
  chrome.py                     header/footer around the canvas (template setting / hooks)
  templates/prblm_builder/      layout_panel.html (the builder), page_canvas.html (the page canvas),
                                demo.html (library); _sidebar_show / _sidebar_close.html (the
                                sidebar's hide / show buttons), _around.html (page content, 2.2)
  templatetags/prblm_builder_tags.py   {% prblm_static %} — static URL + ?v=<version>; {% prblm_field %}
  static/prblm_builder/         builder.js (drives Wagtail's StreamField), builder.css, library.css
                                (the Block library page), fold.js,
                                stream-hook.js (finds the StreamField's JS object), vendor/sortable.min.js,
                                frames.js (measuring frames, margins, overlap), form-columns.js/.css,
                                page-canvas.js (the page canvas), sidebar.js (hide / show the
                                sidebar, phone sheet, re-fit on resize — shared by both editors)
                                (two-column forms), form-columns-site.css
  tests/test_builder.py         generic tests — also runnable inside a host project
  blocks/                       optional app "prblm_builder.blocks" (built-in blocks)
    __init__.py                 builder_blocks() helper
    sections/                   the 21 blocks: site, heroes, content, conversion, media, utility
      base.py                   shared LinkBlock, BackgroundBlock, AnchorBlock, icon choice
    models.py                   ThemeSettings, SiteHeader, SiteFooter, BuilderPage
    fields.py                   Builder page body: built-ins + PRBLM_BUILDER_PAGE_EXTRA_BLOCKS
    theme.py                    theme values → CSS variables
    chrome.py                   which header/footer a page shows
    icons.py                    the built-in line icons
    templatetags/prblm_blocks.py  prblm_assets, prblm_header/footer, pbk_icon, pbk_image
    templates/prblm_builder/blocks/  one template per block + builder_page.html
    static/prblm_builder/blocks/     blocks.css, blocks.js, link-block.js (link type switch)
    wagtail_hooks.py            Theme / Headers / Footers menu items, canvas header/footer
tests/                          test project for this repo (not shipped)
  settings.py, urls.py          minimal Wagtail settings
  testapp/                      StandardPage + edge-case blocks; BlocksPage (built-ins); page types
                                sharing a block name, without the builder, ShellPage (real-page previews),
                                CanvasEventPage / CanvasMixedPage (the page canvas)
  helpers.py                    shared test helpers (editor URLs, builder config, seeded sections)
  test_editor.py                the Content tab: editor setup, wiring, saving, copies, fallback
  test_canvas.py                section settings + swatches, copy & paste, drafts, frames, overlap
  test_demo_content.py          demo content chain, field by field, "Not edited yet"
  test_palette_and_library.py   palette groups / order / notes, Block library, source line
  test_previews.py              preview frames: site assets, template, per-site settings, errors
  test_from_page.py             previews from the real page: head, wrapper, header/footer, failures, notes
  test_page_canvas.py           the page canvas: which pages, the editor, rendering the form, matching, the tag
  test_v22.py                   2.2: the page's content around the sections, sidebar / phone markup
  test_chrome.py                headers, footers, page options
  test_options.py               settings
  test_form_columns.py          two-column block forms
  test_blocks*.py, test_builder_page.py   built-in blocks, the Builder page
  test_cleanup.py               demo-content records removed with their page; cleanup command
  test_package.py               package metadata, compatibility, migrations, public names
  examples/, test_examples.py   the code from docs/EXAMPLES.md, checked
runtests.py                     runs all tests against tests/
.github/workflows/test.yml      CI: tests on Python 3.12–3.15 (latest Wagtail) and Wagtail 7.0 + wheel check
.github/workflows/release.yml   on a v* tag: test, build, attach wheel + sdist to the release
README.md                       what it is, quick start, where to read next
docs/GUIDE.md                   feature guide: every feature, one at a time
docs/SETTINGS.md                every PRBLM_BUILDER_* setting
docs/TROUBLESHOOTING.md         symptoms and fixes, by topic
docs/UPGRADING.md               notes per version
docs/DEVELOPMENT.md             this file
docs/EXAMPLES.md                copy-paste models and blocks for every feature
docs/PREVIEWS.md                step by step: make previews match your site
docs/DEVELOPMENT_HISTORY.md     architecture, design decisions, bugs + lessons, roadmap
docs/plans/                     the plan behind each release
CHANGELOG.md                    what changed in each release
```

## Working on the plugin

```bash
git clone git@github.com:prblmcodes/prblm-builder.git
cd prblm-builder
python -m venv .venv && source .venv/bin/activate
pip install -e .
python runtests.py                                   # all tests
python runtests.py tests.test_options                # one module
python runtests.py makemigrations                    # after changing tests/testapp/models.py
python runtests.py makemigrations prblm_builder_blocks   # after changing the built-in blocks
python runtests.py makemigrations prblm_builder          # after changing prblm_builder/models.py
```

New migrations: `makemigrations` makes them depend on the newest `wagtailcore` migration
of your Wagtail. Lower that to `('wagtailcore', '0094_alter_page_locale')` by hand (a test
fails otherwise), so the plugin keeps installing on Wagtail 7.0.

Inside a host project you can also run the generic tests against its own models:
`python manage.py test prblm_builder` (needs a page model whose StreamField has a
`rich_text` block).

Releasing: bump `version` in `pyproject.toml`, add a `CHANGELOG.md` entry, commit, then
`git tag -a vX.Y.Z -m "…" && git push origin main vX.Y.Z`. The **Release files** workflow
tests the tag, checks it matches the version, builds the wheel and source archive and
attaches them to the GitHub release (creating a draft if there's none yet) — write the
notes and publish it.

The design record — architecture, every decision, bugs and lessons, roadmap — is
[DEVELOPMENT_HISTORY.md](DEVELOPMENT_HISTORY.md); the plan behind each release is in
[plans/](plans/).
