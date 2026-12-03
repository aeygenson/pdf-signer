# PDF Signer: architecture (v1)

Based on `docs/design.md` v0.2 (product design, Russian). This file is the technical
contract for the five feature tasks and the final acceptance pass in design §10.
Later tasks add modules and register their actions with the existing window.

## 1. Stack and licences

| Component | Version policy | Licence | Note |
|---|---|---|---|
| Python | 3.14 (`requires-python = ">=3.14,<3.15"`) | PSF | |
| PySide6 (Qt 6) | `PySide6-Essentials==6.12.0` | LGPL-3.0 | Qt and Shiboken from the wheels |
| PyMuPDF | `PyMuPDF==2.2` | AGPL-3.0 | See LICENSE for the project licence |
| python-docx, openpyxl | Exact runtime pins | MIT | Word and Excel package writers |
| lxml, et-xmlfile, typing-extensions | Exact runtime pins | BSD-3-Clause, MIT, PSF-2.0 | Dependencies of the Office writers |
| pytest, pytest-qt | dev extras, exact pins | MIT | `[project.optional-dependencies] dev` |
| Fonts (task 3) | bundled files in `pdf_signer/resources/fonts/` | SIL OFL 1.1 | each font keeps its `OFL.txt` next to it |

Direct runtime dependencies use exact pins. Pip resolves the transitive dependencies
declared by those wheels. The licence table is repeated in
`THIRD_PARTY.md` (developer creates it). No other runtime dependency without the
user's approval (see design file "Ask first"). No network access at runtime: no
`QtNetwork`, no `urllib`/`requests` imports anywhere in `pdf_signer/`.

## 2. Module layout

```
pyproject.toml              build (setuptools), deps, pytest config, entry point
install.sh / uninstall.sh   no sudo, see §9
packaging/                  pdf-signer.desktop.in, icon (SVG)
pdf_signer/
  __init__.py               __version__
  __main__.py               `python -m pdf_signer [file.pdf]` -> app.main()
  app.py                    QApplication setup, CLI args, wires settings/i18n/theme, MainWindow
  paths.py                  config_dir(), data_dir(), library_dir(): honour $HOME/XDG at call time
  settings.py               Settings dataclass + load/save (atomic, tolerant)
  i18n.py                   translation layer (§6)
  strings/                  ru.py, en.py: plain dicts KEY -> text
  themes.py                 palettes + apply_theme (§7)
  core/                     NO Qt widgets here, importable headless
    document.py             PdfDocument wrapper around pymupdf.Document
    geometry.py             coordinate mapping (§3)
    search.py               text search -> list of (page, rects in PDF points)
    pagetext.py, area.py     positioned text, whiteout filtering and area raster limits (task 20)
    links.py                PDF link hotspots in canonical coordinates and local destinations
    render.py               page -> QImage (needs QtGui only)
    export/                 PDF resource preflight and page extraction, neutral content, format writers
  ui/
    main_window.py          menus, toolbar (with free slot), status bar, dock layout
    page_view.py            continuous strip: QGraphicsView + lazy PageItem
    text_selection.py       page text cache, caret selection and plain text clipboard
    area_tool.py            page-local rectangle and composited PNG clipboard
    page_links.py           page link hit testing and desktop URL handoff
    thumbnails.py           collapsible thumbnails panel
    search_bar.py           Ctrl+F bar
    settings_dialog.py      language, theme, dark-page option
    recent.py               recent-files menu helper
  resources/                icons, (fonts later)
tests/                      pytest, headless, conftest.py generates sample PDFs
```

Added by later tasks (new files only):

| Task | New modules | Hooks used from task 1 |
|---|---|---|
| 2 overlay + save + page ops + passwords | Full list and interfaces in `docs/design/task-002.md`: `core/{overlay,undo,pageops,bake,save,datefmt,fonts}.py`, `ui/{overlay_items,text_editor,tools,save_actions,page_actions,password_dialog,thumbnail_delegate,date_settings}.py`; overlay font DejaVu Sans (Bitstream Vera licence, not OFL) in `resources/fonts/` | `PageView` scene layers, `geometry`, toolbar slot, `MainWindow.set_document()` |
| 3 signature library | Full list and interfaces in `docs/design/task-003.md`: `library/{model,store,hand_fonts,imaging,render_typed,scan_source,from_scan}.py`, `core/bake_image.py`, `ui/{signature_menu,signature_paint,signature_tool,library_dialog,library_people,typed_dialog,scan_dialog,scan_view,scan_preview}.py`, handwriting fonts in `resources/fonts/handwriting/` | `paths.library_dir()`, i18n, overlay items, bake. Hotkeys are stored per item in `library.sqlite3` |
| 7 forms (planned as task 4) | Full list and interfaces in `docs/design/task-007.md`: `core/forms*.py`, `core/forms_undo.py`, `ui/form_{actions,layer,editors}.py`. Values go into the live document by an xref-level writer (no MuPDF field API, no JS); fonts: standard-14 field font if it can show the text, else bundled DejaVu embedded and set in `/DA` and `/DR`; flatten and orphan-field pruning run in `bake` right after `select`, before overlays | `PageView` form layer (z 10), `bake` pipeline, `SaveActions`, undo stack |
| 5 Word/LibreOffice | `core/convert.py`, `ui/conversion_dialog.py` | Open the temporary conversion result as a pathless `PdfDocument` via `MainWindow.set_document()`. Retain the original path in the conversion workflow for the proposed save name. |
| 10a Windows + macOS code | `paths.py`, `core/platform.py`, `core/office/`, `core/share/`. Task 11 adds `app.create_window`, `ui/open_events.py`, `ui/shortcuts.py` and CI on Linux, Windows and both macOS architectures. Word, Pages and native sharing are tracked in `docs/design/task-010.md`. | `paths.*` as the only place that knows OS directories |
| 10a-3 Windows share | `core/share/{backends,host_env,windows,windows_apps,windows_files,windows_mail,windows_mapi}.py` | `ShareService` selects the backend. Windows mail runs in a separate helper process and file copying uses the existing Qt clipboard action. |
| 10a-4 macOS share | `core/share/{macos,macos_bridge,macos_files}.py` | The bridge owns PyObjC imports and schedules AppKit calls on the main thread. Finder and app launches use argv, and Cocoa services receive file URLs. |
| 10b installers | `packaging/windows/`, `packaging/macos/`, `packaging/doctypes.py`, `.github/workflows/package.yml`, [installation instructions](install.md) | done |
| 7 acceptance | Full design §9 acceptance pass on all three systems | Existing viewer and editing entry points |
| 19 editable PDF export | `core/export/`, `ui/export_{actions,dialog,stepper,worker}.py` | Reuse the save snapshot on the GUI thread. A worker writes the chosen format atomically from extracted content. |

New keys go into the existing `strings/*.py`; new settings fields get defaults in
`Settings` (§5). Neither needs a migration.

## 3. Coordinates

Three spaces:

1. **PDF space**: PDF points (1/72 in), origin bottom-left in the PDF spec. We never
   use that directly; we use **PyMuPDF "page space"**: points, origin top-left, y down,
   in the **unrotated** page frame (`page.mediabox`/`cropbox` ignoring `/Rotate`).
   This is the *canonical space*: overlay items store their geometry here, search
   rects are returned here, and baking writes here.
2. **Display space**: the page as the user sees it (after `/Rotate` of 0/90/180/270),
   in points, origin top-left of the displayed page. `page.rect` in PyMuPDF is the
   displayed (rotated) rect, `page.rotation` the angle.
3. **Scene and screen**: scene coordinates are display points plus the page item's
   strip offset. `mapToScene` undoes scrolling and logical zoom for a viewport point.
   Use `PageItem.mapFromScene` to subtract the offset and
   `PageGeometry.to_canonical` to undo page rotation. Raster dimensions use
   `zoom * dpr` where DPR is the device pixel ratio.

`core/geometry.py` provides (pure functions, no Qt):

```python
@dataclass(frozen=True)
class PageGeometry:
    width: float      # unrotated page width, points (cropbox size)
    height: float     # unrotated page height, points
    rotation: int     # 0, 90, 180, 270 (normalised from any multiple of 90)
    @property display_size -> (w, h)   # swapped for 90/270
    def to_display(self, x, y) -> (x, y)      # canonical -> display points
    def to_canonical(self, x, y) -> (x, y)    # display -> canonical (exact inverse)
    def rect_to_display(self, rect) -> rect   # normalised (x0<x1, y0<y1)
    def rect_to_canonical(self, rect) -> rect
def scale_for(zoom: float, dpr: float) -> float  # = zoom * dpr
```

Mapping for a canonical point `(x, y)`, W, H = unrotated size:

| rotation | display x | display y |
|---|---|---|
| 0 | x | y |
| 90 (clockwise) | H − y | x |
| 180 | W − x | H − y |
| 270 | y | W − x |

`to_canonical` is the inverse. Required property (tested): round trip is identity for
all four rotations, and display size equals `page.rect` size from PyMuPDF. Non-zero
cropbox origin: canonical space is relative to the cropbox top-left (`page.rect`
semantics of PyMuPDF with rotation 0 already include that); the developer verifies
with a test page that has a cropbox offset. Fractional sizes are not rounded.

Rendering: `page.get_pixmap(matrix=Matrix(s, s), alpha=False)` with `s = zoom * dpr`
renders the *displayed* (rotated) page, so display space → pixels is a uniform scale.
Items in the scene are laid out in display points and the view applies `zoom`; images
are rendered at `zoom * dpr` pixels and tagged `setDevicePixelRatio(dpr)`, so they are
sharp on HiDPI. For a page whose full raster exceeds its share of the render
budget, the queue rasterizes the visible portion at the requested resolution.
Overlay items (task 2) live in display space on screen but their
**model** stores canonical coordinates, converted with `PageGeometry`; this makes them
immune to later page rotation by the user (task 2 recomputes display only).

## 4. Document, rendering and viewer

`core/document.py`:

```python
class PdfDocument:
    @classmethod open(path) -> PdfDocument         # raises PdfOpenError(reason)
    path: Path | None
    page_count: int
    def geometry(i) -> PageGeometry
    def render(i, scale, dark=False) -> QImage     # lazy, no caching here
    def search(text) -> list[SearchHit]            # (page, [rects canonical])
    def links(i) -> list[PageLink]                 # canonical hotspots for one page
    def thumbnail(i, max_edge) -> QImage
    def close()
```

Errors: file missing, not a PDF, encrypted needing a password (v1: refused with a
clear message, no password prompt), zero pages → `PdfOpenError`; UI shows a message
box and keeps the previous document open. The document is opened from the path and
never modified by task 1. Because PyMuPDF documents are not thread-safe, **all
MuPDF calls happen in the GUI thread**; smoothness comes from rendering only visible
pages (+1 page margin), one page per event-loop tick (`QTimer.singleShot(0)` queue,
nearest-to-viewport first), and a bounded LRU cache of QPixmaps (`PageView`, about
256 MB budget counted by pixel size). Page *sizes* for all pages are read at open
(cheap) so the strip layout and scrollbar are exact without rendering.

`ui/page_view.py`: `QGraphicsView` + `QGraphicsScene`. One `PageItem`
(`QGraphicsObject`) per page placeholder (white rect, correct size) positioned in a
vertical strip with gap 12 pt. `PageItem.paint` draws its cached pixmap or the
placeholder and schedules a render. After zoom change: layout scales instantly using
old pixmaps (fast blurry preview), then sharp renders replace them (debounced 100 ms).
Scene has fixed z-layers for later tasks: 0 page, 10 form widgets, 20 overlay items,
30 search highlights, 40 selection handles. Zoom modes: `Custom(float)`, `FitWidth`,
`FitPage`; fit modes are re-applied on viewport resize, including divider movement
and panel toggling. The viewport keeps its document position on resize, subject to
the scroll bounds. Custom zoom retains its scale. Range 10%–800%.
Ctrl+wheel zooms around the cursor. Search highlights are drawn from canonical rects
via `PageGeometry`.

Each page reads its link annotations lazily on interaction and caches them for the
life of its page item. Link hotspots use the same canonical coordinates as search.
Qt maps the pointer through the view transform and `PageGeometry` converts from
rotated page coordinates before hit testing. Internal destinations navigate in the
strip. An explicit left click on an HTTP, HTTPS, or mailto link hands the address to
the system handler through `QDesktopServices`. Other actions show a translated
status message. The viewer makes no network requests.

Dark page mode: `render(..., dark=True)` inverts the pixmap in the QImage
(`QImage.invertPixels`), only for on-screen cache; the cache key includes `dark`.
It is never used by any save path (tasks 2+ bake from the PDF, never from screen
pixmaps).

`ui/thumbnails.py`: single-column `QListView` in a horizontal splitter. The
thumbnail longest edge defaults to 200 logical pixels and can range from 100–400.
The divider, Ctrl+wheel over the list, and the View menu size actions resize the
panel and thumbnails together. Dragging the divider to the left edge collapses
the panel. The View menu, F4, and the toolbar share the visibility action.
Thumbnails are painted by a custom delegate from a `QPixmap` role in a `ListMode`
view (task 2 replaced QIcon/IconMode painting; see `docs/design/task-002.md` Part 0).
Visible thumbnails render one per tick at the current icon size and device pixel
ratio. A size or pixel ratio change invalidates the thumbnail cache. Page numbers
appear below the images. Clicking a thumbnail scrolls the strip, and scrolling the
strip highlights the current thumbnail.

## 5. Settings and data locations

Locations resolved at call time from `$HOME` (so tests and install checks use a temp
HOME):

| What | Path | Perms |
|---|---|---|
| Settings | `~/.config/pdf-signer/settings.json` | dir 0700, file 0600 |
| Library (tasks 3 and 16) | `library.sqlite3` in the OS data directory, with legacy data in `legacy-library/` | dir 0700, file 0600 on POSIX |
| venv, fonts, icon (installer) | `~/.local/share/pdf-signer/venv`, … | |
| Launcher | `~/.local/bin/pdf-signer` | 0755 |
| Desktop file | `~/.local/share/applications/pdf-signer.desktop` | |

The standard-library SQLite store updates images and metadata in one transaction.
Startup verifies the old index and PNGs against the new database before publishing
it and moving the legacy files. The signature manager imports and exports a
versioned JSON bundle for the whole library.

`$XDG_CONFIG_HOME` / `$XDG_DATA_HOME` are honoured when set and absolute.

On POSIX, settings and the signature library share the same ancestor checks.
A group-writable ancestor is allowed when owned by the current user or root
and its group is the user's primary group, has the user's name, and has no
other listed members or primary accounts. Symlinked ancestors, foreign owners,
and world-writable ancestors are rejected, with the existing exception for
system-owned sticky directories such as `/tmp`. The app still enforces 0700 on
private storage directories and 0600 on library files. If the library cannot
be opened, the status bar, Signature menu and Manage signatures dialog explain
the failure.

`settings.json` (versioned, unknown keys preserved on save):

```json
{"version": 1, "language": "ru"|"en"|null, "theme": "system"|"light"|"dark",
 "dark_pages": false, "recent_files": ["/abs/path.pdf", ...], "date_format": "iso",
 "zoom_mode": "fit_width", "window": {"w":1100,"h":800},
 "thumbnail_size": 200, "thumbnail_width": null, "thumbnails_visible": true}
```

`Settings.load(path)` never raises: missing file, empty file, invalid JSON, wrong top
level type, wrong value types or unknown enum values → defaults for exactly the
broken fields (valid fields are kept), and the broken file is renamed to
`settings.json.bad` (overwriting an older `.bad`) so the user's data is not lost
silently; a warning is logged. `language: null` means "not chosen yet": the first run
picks from `QLocale.system()` (`ru*` → ru, otherwise en) and writes it. `recent_files`:
max 10, absolute, deduplicated, most recent first; entries whose file no longer exists
are hidden in the menu and dropped on next save. `Settings.save()` is atomic (§8
helper `atomic_write_bytes` lives in `paths.py`/`core/fsutil.py` and is reused by task
2 and 4). Later fields get defaults; `version` is bumped only for incompatible changes.
Thumbnail size is clamped to 100–400 for integer values. A null panel width
derives the width from the thumbnail size and widget margins. A collapsed panel
retains its last usable width.

## 6. Translations

No project Qt Linguist files or translation build step. `strings/ru.py` and
`strings/en.py` are dictionaries. Standard Qt controls use Qt's bundled Russian
catalog when Russian is selected. API:

```python
def tr(key: str, **fmt) -> str            # looks up current language; format with str.format
def set_language(lang: str) -> None       # "ru" | "en"; emits Translator.changed
translator.changed: Signal()              # widgets connect and call retranslate()
```

Rules: every user-visible string (menus, buttons, dialogs, tooltips, status text,
error messages, window titles) uses `tr("key")`; missing key in the current language
falls back to en, then to the key itself and logs a warning; plurals use separate keys
(`status.pages.one/few/many/other` with a small `plural(lang, n)` helper; ru uses the
one/few/many rule). Each window/dialog has `retranslate()` that re-sets all texts;
language switch calls `set_language` which emits `changed`, so no restart. Test:
`set(ru.keys()) == set(en.keys())`, every `{placeholder}` set equal in both, and a
source scan that all `tr("…")` literal keys used in `pdf_signer/` exist. Log messages
and exceptions for developers stay English and are not translated; messages shown
to the user are keys.

## 7. Themes

`themes.py`: `apply_theme(app, mode)` with mode `system|light|dark`. Implementation:
Fusion style + a `QPalette` for light and for dark (explicit, no stylesheet
dependency); `system` follows `app.styleHints().colorScheme()` and reconnects to
`colorSchemeChanged` so it switches live when KDE changes. `light`/`dark` call
`styleHints().setColorScheme(...)` (Qt ≥ 6.8) and set the palette. Switching at runtime
re-applies palette to the app; custom-painted widgets (page strip background, handles)
read colours from `QApplication.palette()` and repaint on `QEvent.ApplicationPaletteChange`.
The page itself is always rendered as paper; only the optional `dark_pages` setting
changes the on-screen pixmap (§4).

## 8. Overlay items and saving (designed now, built in task 2+)

- **Model before view**: overlay items are plain dataclasses in canonical page space
  (`page_index`, `rect`, kind-specific payload: text/size/colour, date, check, whiteout,
  signature image id). `ui/overlay_items.py` shows them as QGraphicsItems and writes
  changes through `QUndoCommand`s on the model. Nothing touches the PDF until saving.
- **Bake**: `core/bake.py` takes the original path plus the model and produces a new
  PDF in memory/temp file: open original with PyMuPDF, for each item with page
  rotation handled by converting to unrotated page space and using
  `page.insert_textbox`/`insert_image(…, rotate=page.rotation)`/`draw_rect` (whiteout
  before text/images); page rotate/delete operations are applied first; form fields
  (task 3) are written before overlays. Fonts: embedded Unicode font for Cyrillic.
  Images are PNG with alpha (no white box).
- **Atomic save**: `atomic_write(target, data_or_writer)`: write to a temp file in the
  **same directory** (`tempfile.mkstemp(dir=…, prefix=".name.", suffix=".tmp")`),
  `flush`+`os.fsync`, copy mode of the target if overwriting, `os.replace`, fsync the
  directory; on any exception remove the temp and re-raise, leaving the original
  untouched. Then re-open the saved file with PyMuPDF to verify page count before
  reporting success (and before replacing, when saving over the original). "Save as"
  never writes to the source path; save over it only after a confirmation dialog.
  Running twice gives the same file; a crash leaves only a stray `.tmp` file.
  Task 1 delivers `atomic_write_bytes` (used by settings) so task 2 reuses it.

## 9. Installation

`install.sh` (bash, `set -euo pipefail`, no sudo, refuses to run as root): resolves
`$HOME`, finds `python3.14` (error with a clear message if absent), creates the venv in
`~/.local/share/pdf-signer/venv`, installs the project there from the repo checkout
(`PIP_NO_CACHE_DIR=1 pip install .`; pins from pyproject make it reproducible; offline wheels dir optional
via `PIP_FIND_LINKS`), writes the launcher `~/.local/bin/pdf-signer` (exec the venv
python `-I -m pdf_signer "$@"` so imports resolve independently of the working
directory and Python environment variables), installs icon to
`~/.local/share/icons/hicolor/scalable/apps/pdf-signer.svg`, writes
`~/.local/share/applications/pdf-signer.desktop` (`Exec=<launcher> %f`,
`MimeType=application/pdf;`, `Icon=pdf-signer`, `Categories=Office;Viewer;`), runs
`update-desktop-database` if present. Idempotent (second run = same state).
`uninstall.sh` removes launcher, desktop file, icon and the venv and app files;
it **keeps** `library.sqlite3`, `legacy-library/` and any remaining legacy files and asks (`[y/N]`, default no, no prompt
bypass when stdin is not a tty: keep) before deleting them; it never touches
`~/.config/pdf-signer/settings.json` unless the user answers yes to a second question.
Empty dirs it created are removed. Both scripts take `$HOME` as given (so tests use a
temp HOME) and are shellcheck-clean.

## 10. Testing

The pytest suite defaults to `QT_QPA_PLATFORM=offscreen` in `tests/conftest.py`.
Set `PDF_SIGNER_REAL_DESKTOP=1` to run tests marked `real_desktop` on native Qt.
pytest-qt provides a session `QApplication` fixture. Sample PDFs are generated
in `conftest.py` with PyMuPDF (N pages with known text, one page with `set_rotation(90)`,
one with a cropbox offset); no binary fixtures in git. Tests use `tmp_path` and
monkeypatch `HOME`. Core logic (`geometry`, `search`, `settings`, `i18n`) is tested
without widgets; UI smoke tests use pytest-qt only where needed (theme switch applies
palette, main window opens a document). Run: `QT_QPA_PLATFORM=offscreen python -m pytest -q`.
CI runs the full suite and quality gate on Ubuntu, Windows and Apple Silicon macOS, with
LibreOffice required. Windows and macOS also run native Qt tests and capture screenshots of the app
and desktop in both themes. The deferred live checks and artifact details are in [Run from source](run-from-source.md).

## 11. Conventions

**File size limit (user requirement, design.md 8а): no `.py` file in `pdf_signer/` or
`tests/` longer than 300 lines.** Enforced by `tests/test_file_size.py`, which fails
and names the offending files. When a module grows, split it by responsibility (for
example `ui/page_view.py` → `page_view.py` + `page_item.py` + `render_queue.py`);
never raise the limit. Small, readable functions.

**Cross-platform from the start (user requirement, design.md 8а; built in task 6).**
Code outside `paths.py`, `core/platform.py`, `core/office/` (per-OS converters behind one
`OfficeConverter` interface, task 10a), `core/share/` (per-OS share backends behind
one `ShareBackend` interface, task 5) and `packaging/` must not assume Linux
(details: `docs/design/task-010.md`):
no hard-coded `~/.config` / `~/.local` paths, no `/` path joins by string (use
`pathlib`), no shell commands, no POSIX-only calls without a fallback. Permission
bits (0700/0600) are applied on POSIX and skipped silently on Windows. Task 6 adds
`%APPDATA%\pdf-signer` (Windows) and `~/Library/Application Support/pdf-signer`
(macOS) to `paths.py`; nothing else should need to change.

Type hints everywhere; `ruff`-style formatting optional; no global mutable state except
the translator and settings instance passed explicitly into `MainWindow`. Logging with
`logging` (no print). Never log document contents or full paths of the library.
