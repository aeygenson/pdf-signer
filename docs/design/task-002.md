# task-002: thumbnails fix, items on the page, saving, page operations, password PDFs

Contracts: `docs/architecture.md` (A§n), product: `docs/design.md` 3.3, 3.5, 3.5a, 3.6, 5, 8, 8a, 9.
Task 1 is built on, not restructured. Steps 1-8 below each leave a working, checkable program; the user may
live-check after step 1 (thumbnails) before the rest is built.

## Goal
1. Thumbnails are really painted at the requested size at any panel width, zoom and device pixel ratio.
2. The user can put text (Latin/Cyrillic), a date, a check mark, a cross and a whiteout rectangle on a page,
   move, resize, edit, delete and undo them; save the result as a normal PDF (Save as, Save); rotate and delete
   pages (undoable until saved); open password PDFs (and save them without a password).

## Out of scope
Signatures and initials (no toolbar buttons for them), form fields, Word/LibreOffice, Windows/macOS code, page
reordering/insertion, bold/italic, other fonts or colours than black and dark blue,
worker threads, new settings keys, new dependencies, restyling
of task-1 code that this task does not need.

## Part 0 design: why thumbnails are not painted, and the fix

Symptom (reproduced by the user and headless): `iconSize`, `gridSize` and the cached pixmap are right, but
`grab()` shows no page image. Numbers are right, paint is wrong, so the cause is in the *paint path*
`QListView(IconMode)` + `QStyledItemDelegate` + `QIcon(QPixmap with devicePixelRatio)` + `setGridSize`.
I could not run code in the architect role, so the developer finds the cause and records it. Required procedure,
in this order (each result goes into `notes.md`):
1. Write the pixel probe test (Tests §0) first and confirm it FAILS on the current code (command and output).
2. Bisect with a throw-away script (not committed) that builds a plain `QListView` with the same model and
   grabs it at `QT_SCALE_FACTOR=1.5`: (a) IconMode vs ListMode, (b) with and without `setGridSize`,
   (c) QIcon from a pixmap tagged dpr 1.5 vs dpr 1.0 vs a custom delegate painting `QPixmap` directly,
   (d) `viewport().width()` vs the delegate `sizeHint`, `visualRect(index)` of row 0. Candidates in this code:
   the IconMode item rect (the ~20 px mark at the left edge is probably the item rect width, i.e. the delegate
   sees a tiny `option.rect` because IconMode with `gridSize` + `setUniformItemSizes` lays items out from
   `sizeHint`, not from the grid), and the QIcon engine choosing a pixmap by logical size with the dpr tag.
3. State the proven cause in `notes.md` (what was observed for each bisect variant).

Fix (mandatory whatever the cause, because it removes the whole class): stop relying on QIcon painting and on
IconMode layout.
- `QListView` in `ListMode`, `Flow.TopToBottom`, `Movement.Static`, `ScrollPerPixel`, no `setGridSize`,
  `setUniformItemSizes(True)`, `setSpacing(0)`, `ExtendedSelection` (needed by Part 3), `setMouseTracking` off.
- The model returns the rendered `QPixmap` (dpr already set) under a custom role `PixmapRole = UserRole + 1`,
  never `DecorationRole`; `DisplayRole` stays the page number text.
- New `ThumbnailDelegate(QStyledItemDelegate)` in `ui/thumbnail_delegate.py` owns ALL painting and sizing:
  - `sizeHint` = `QSize(viewport_width, edge + LABEL_HEIGHT)` where `edge = view.iconSize().width()` and
    `LABEL_HEIGHT = fontMetrics.height() + 12`. Row height is one constant exposed as `row_height()`; the model's
    visible-range computation (`render_next`) uses it instead of `gridSize()`.
  - `paint`: cell `option.rect`; image box = square `edge x edge` centred horizontally at the top of the cell
    (with 4 px top padding); the pixmap is drawn into its *logical* size (`pixmap.size() / pixmap.dpr`) centred in
    that box (aspect ratio comes from the pixmap itself), scaled down only if larger; then a 1 px border in
    `palette.mid()` around the drawn page image (so a white page is visible on a white list background);
    page number centred under the box with `Qt.AlignHCenter` elided to the cell width.
  - States: selected rows get a `palette.highlight()` rounded background behind the cell; the *current page*
    (model attribute `current_row`, role `CurrentRole = UserRole + 2`) additionally gets a 2 px `highlight`
    frame around the image box. Current page and selection are independent (multi-select in Part 3).
  - While the pixmap is missing, draw an empty bordered placeholder of the page-agnostic box size.
- `ThumbnailModel` keeps `pixmaps: OrderedDict[int, QPixmap]` (replaces `icons`); `current_row` set by
  `Thumbnails.select_page`, which only scrolls and repaints and does NOT change the selection model
  (Part 3 selection rule below). Cache, tick-per-render and DPR invalidation logic stay as in task 1.
- `Thumbnails.resize_icons`: edge = `min(THUMBNAIL_MAX, viewport_width - MARGIN)` as today, but also calls
  `view.doItemsLayout()` + `viewport().update()` after a size change, `view.scheduleDelayedItemsLayout()` is not
  enough for uniform-size items.
- The row range in `render_next` is derived from `view.indexAt()` of the viewport top/bottom plus a margin, so it
  does not depend on layout constants at all.
- Existing test `test_thumbnail_size_controls` uses `model.icons[0].availableSizes()`; adapt it to `model.pixmaps`
  (this is a test change forced by the fix, not a restructuring).

## Changes (files)

New `core/`:
| File | Content |
|---|---|
| `fonts.py` | `overlay_font_path() -> Path` (`pdf_signer/resources/fonts/DejaVuSans.ttf`), `FONT_NAME = "DejaVu Sans"`, `ASCENT`, `DESCENT` (em fractions read once from the file with `pymupdf.Font`), `text_width(text, size) -> float`, `has_glyph(ch) -> bool`. No system font lookup anywhere. |
| `datefmt.py` | See Interfaces. |
| `overlay.py` | `Kind`, `OverlayItem`, `OverlayModel`, text metrics, default sizes, colours. |
| `undo.py` | QUndoCommand subclasses for item operations. |
| `pageops.py` | Page-level commands (`RotatePages`, `DeletePages`) acting on `PdfDocument` + model. |
| `bake.py` | `bake(document, items) -> bytes`. |
| `save.py` | `save_pdf(...)`, `SaveError`, `verify_pdf`, `default_save_name`. |
Changed `core/`: `document.py` (page list, rotate/delete/restore, password open, export), `fsutil.py` (verify hook),
`search.py`/`links.py` callers (map source <-> display index inside `PdfDocument.search/links`).

New `ui/`: `thumbnail_delegate.py`, `overlay_items.py` (scene items + handles), `text_editor.py` (inline editor),
`tools.py` (tool state, toolbar widgets), `save_actions.py` (save/save-as/unsaved prompts as a mixin-free helper
class used by `MainWindow`), `page_actions.py` (page menu, thumbnail context menu, targets),
`password_dialog.py`, `date_settings.py` (date format widgets for the settings dialog).
Changed `ui/`: `thumbnails.py`, `main_window.py` (stays under 300 lines by moving logic into the helpers above),
`page_view.py` (`reload_layout`, key handling, tool mouse routing), `page_item.py`, `settings_dialog.py`.
Resources: `pdf_signer/resources/fonts/DejaVuSans.ttf` and `DejaVu-LICENSE.txt` next to it (copied from
`/usr/share/fonts/truetype/dejavu/` and the fonts-dejavu-core licence text; this is a one-time copy, nothing
reads system fonts at run time). DejaVu is NOT SIL OFL (Bitstream Vera licence + public domain changes; free to
bundle and embed): `THIRD_PARTY.md` gets the row and A§1 note. Why DejaVu: already on the machine, covers Latin
and Cyrillic, small, no extra dependency.
Strings: every new user text in `strings/ru.py` and `strings/en.py` (groups `tool.*`, `item.*`, `date.*`,
`save.*`, `page.*`, `password.*`, `undo`, `redo`, `title_modified`); the existing i18n test enforces equality.
Tests: see Tests. Every file stays under 300 lines.

## Interfaces

### Coordinates and items (A§3, A§8)
Items store geometry in canonical page space, keyed by the SOURCE page index (the page index in the file as
opened; stable when pages are deleted).

```python
class Kind(StrEnum): TEXT="text"; DATE="date"; CHECK="check"; CROSS="cross"; WHITEOUT="whiteout"

@dataclass
class OverlayItem:
    id: int                  # unique per OverlayModel, never reused
    kind: Kind
    page: int                # source page index
    rect: Rect               # canonical (x0, y0, x1, y1), normalised, inside the page
    turn: int = 0            # page rotation (0/90/180/270) at creation: orientation of the item's own frame
    text: str = ""           # TEXT and DATE only (DATE stores the formatted string; it is editable)
    size: float = 14.0       # font size in points, TEXT and DATE only, 4..200
    color: str = "black"     # "black" | "blue"; used by TEXT, DATE, CHECK, CROSS
```
*Item frame.* The item is laid out upright in the display frame of a page whose rotation is `turn`:
`frame_rect = PageGeometry(W, H, turn).rect_to_display(rect)`; `rect = PageGeometry(W, H, turn).rect_to_canonical(frame_rect)`.
Its on-screen rotation is `(current_page_rotation - turn) % 360` clockwise about the frame top-left; so an item
placed on a page shown at 90 degrees reads upright, and if the user rotates the page afterwards the item turns
with the page content (design 3.6 "stay in place on the page content"). Display rect for the scene =
`PageGeometry(W, H, current_rotation).rect_to_display(rect)`. No other conversion exists anywhere; view and bake
both use these two lines.
*Text box.* TEXT/DATE `rect` is always derived. Its width is the widest line (min 0.5*size for empty text).
Its height is the line count times `size * (ASCENT - DESCENT) * 1.15`, shared by view and bake.
The frame top-left stays fixed when text or size change. The first baseline is `y0 + size * ASCENT`.
Each next baseline advances by one line height. CHECK/CROSS: square, default 18 pt.
WHITEOUT: free rectangle, minimum 4 x 4 pt.
Colours: `COLORS = {"black": (0, 0, 0), "blue": (0.04, 0.13, 0.45)}` (0..1 floats, used by view and bake).
Text sanitising (`sanitize_text(s) -> tuple[str, bool]`, bool = something was dropped): NFC, drop control
characters other than newlines and characters for which `has_glyph` is False, max 500 chars and 20 lines. A dropped
character shows a status-bar message `item.unsupported_char`.

```python
class OverlayModel(QObject):     # QtCore only, headless
    item_added = Signal(object); item_removed = Signal(int); item_changed = Signal(object)
    def add(self, item: OverlayItem) -> None            # raises ValueError for duplicate id / bad data
    def remove(self, item_id: int) -> OverlayItem
    def get(self, item_id: int) -> OverlayItem
    def items_on(self, source_page: int) -> list[OverlayItem]   # creation order
    def replace(self, item: OverlayItem) -> None        # same id, emits item_changed
    def next_id(self) -> int
    def clear(self) -> None
```
Z-order everywhere (view and bake): all WHITEOUT items of a page first, then the other kinds in creation order.
View z-values: whiteout 20.0, others 20.5 (layer 20, A§4); selection handles 40.

### Undo (`core/undo.py`, `core/pageops.py`)
One `QUndoStack` per opened document, owned by the window (`self.undo_stack`), cleared and `setClean()` when a
document is (re)loaded or saved. Commands (all store plain old/new values, never widgets; `redo()` and `undo()`
are each idempotent when applied twice in a row because they set absolute values, not deltas):
`AddItem`, `RemoveItems(ids)` (restores items with the same ids and creation order), `ChangeItem(old, new)`
(move, resize, text edit, size, colour: one command per finished gesture, i.e. on mouse release or edit commit; a
gesture that changes nothing pushes nothing), `RotatePages(source_pages, delta)`, `DeletePages(source_pages,
positions)` (undo reinserts at the same positions). Command texts are `tr()` keys. Edit menu: Undo (Ctrl+Z),
Redo (Ctrl+Shift+Z, Ctrl+Y). `Delete` is handled in `PageView.keyPressEvent` (not a window shortcut, so it
never fights with the search field). While the inline editor has focus, Ctrl+Z / Ctrl+Shift+Z act on the editor's
own text undo (`PageView` accepts `ShortcutOverride` then), not on the stack.

### Dates (`core/datefmt.py`)
```python
PRESETS = ("iso", "dmy", "mdy", "long_ru", "long_en")       # YYYY-MM-DD | DD.MM.YYYY | MM/DD/YYYY | "28 ноября 2026" | "November 28, 2026"
def format_date(day: date, fmt: str, language: str) -> str  # fmt: preset key or "custom:<pattern>"; unknown -> "iso"
def validate_pattern(pattern: str) -> bool                  # 1..40 chars and at least one token
```
Custom tokens, longest match first, case-sensitive, everything else literal: `YYYY`/`ГГГГ` year, `YY`/`ГГ`
two-digit year, `MMMM`/`ММММ` month name in the UI language (ru: genitive "ноября"), `MM`/`ММ` month 01-12,
`DD`/`ДД` day 01-31. (Cyrillic letters are accepted because the design example is `ДД/ММ/ГГ`; Latin and
Cyrillic look-alike letters are listed explicitly, no case folding.) `long_ru` is always Russian and `long_en`
always English. Setting stored in the existing `settings.date_format` string as the preset key or
`custom:<pattern>`; existing validation (non-empty string) is enough, an invalid stored pattern is treated as
`iso` when used. No settings schema change. Settings dialog gets a combo of the five presets (each labelled with
today's date in that format) plus "Custom", a pattern field and a live preview label; an invalid pattern shows
`date.invalid` in the preview and is not saved (previous value kept). The date tool formats today's date
(`date.today()`) at placement.

### Document (`core/document.py`)
```python
class PdfPasswordError(PdfOpenError):   # reason "error.password"
    wrong: bool                         # False: password needed, True: the given password was wrong
class PdfDocument:
    @classmethod open(path, password: str | None = None) -> PdfDocument
    was_encrypted: bool                 # file was encrypted when opened (password or permissions)
    suggested_path: Path | None = None  # task 5 sets it for path-less documents
    order: tuple[int, ...]              # source indices of the pages currently shown, in order
    def source_index(i) -> int ; def display_index(source) -> int | None
    def rotation(i) -> int
    def rotate(i, delta: int) -> None   # delta +-90; in-memory page.set_rotation + geometry refresh
    def delete(i) -> int                # hides display page i, returns its source index; last page -> ValueError
    def restore(source: int, position: int) -> None
    def export_bytes() -> bytes         # tobytes(encryption=PDF_ENCRYPT_NONE, garbage=0) of ALL source pages
```
`geometry/render/thumbnail/links` take a display index and map through `order`; `search` returns display
indices and drops hits on deleted pages; links to a deleted page are ignored. The constructor no longer raises
for `needs_pass` (that moved into `open`). `open`: `needs_pass` and `password is None` -> `PdfPasswordError(wrong=False)`;
`authenticate(password)` returning 0 -> `PdfPasswordError(wrong=True)`; the document is closed on every failure.
The password is used only inside `open` and is not stored on any object. The working document is never saved in
place; all saving goes through `export_bytes` + `bake`, so Save/Save as can run any number of times with the same
result.

### Bake (`core/bake.py`)
`bake(document: PdfDocument, items: Iterable[OverlayItem]) -> bytes`:
1. `raw = document.export_bytes()`; `out = pymupdf.open("pdf", raw)` (a copy; the working document is untouched).
2. `out.select(list(document.order))` (deleted pages dropped, kept order). Rotations are already in `raw`.
3. For each kept page, items of that source page: whiteouts first, then the rest in creation order. Geometry:
   canonical rect/points -> PyMuPDF insert space. PyMuPDF's drawing methods on a page with `/Rotate` do not
   necessarily use the canonical frame, so the developer wraps this in ONE function `to_insert_space(page, x, y)`
   and proves it with the rotated-page tests (Tests §2); the contract is only the observable result.
   - WHITEOUT: add a redaction annotation per rectangle with white fill, then apply redactions once per page
     before drawing overlays. Remove covered text and blank only the covered pixels of images. Record the
     vector line art option and rationale. Localized tool text and Save confirmation can describe removal.
   - TEXT/DATE: for each line, `insert_text(baseline_point, line, fontsize=size, fontname="ovl", fontfile=overlay_font_path(),
     color=..., rotate=<angle so that the text is upright in the item frame>)`; no textbox, so nothing can be
     silently clipped. Text is embedded, not outlined.
   - CHECK/CROSS: `draw_polyline` with round caps and joins, stroke width `0.10 * side`; fractions in the frame
     box (x right, y down): check `(0.15,0.55) (0.40,0.80) (0.85,0.20)`; cross `(0.18,0.18)-(0.82,0.82)` and
     `(0.82,0.18)-(0.18,0.82)`; points go through frame -> canonical -> insert space.
4. `return out.tobytes(garbage=3, deflate=True, encryption=pymupdf.PDF_ENCRYPT_NONE)`; `out.close()`.
The font must be embedded once per file, not once per page or per item (a test bounds the output size).
Cropbox pages: canonical space is relative to the cropbox top-left (A§3); one test page has an offset cropbox.

#### Whiteout retention audit (round 2 user decisions)

| PDF location | Policy |
|---|---|
| Page thumbnail `/Thumb`, application data `/PieceInfo`, image `/Alternates` | Strip on every save, prune unreachable objects, and audit retained images on whiteout saves. |
| Page `/Metadata` (XMP) | Strip on the page with a whiteout. Audit retained streams on other pages. |
| Page contents, nested or shared Form XObjects, image resources, inline images, masks | Apply redaction; verify covered text and known affected image data in the serialized result. Audit every image xref, including images outside page resources. |
| Annotations, widgets, appearance states, popups and replies | Overlap triggers the approved page-image fallback. The replacement detaches annotation dictionaries and appearances. Audit any retained objects on other routes. |
| Optional-content `/OC`, resource properties and marked content | Use the approved page-image fallback on a whiteout page that uses optional content. The image preserves the current view with the whiteout applied and detaches the original layers. Inspect enabled-layer text and images for shared copies. |
| Outline titles, document Info and XMP, annotations' text and form data, tagged PDF and accessibility strings (including `/ActualText`), actions, name trees, and private dictionaries and streams | Audit PDF strings and decoded payloads for covered text. A page-owned retained copy triggers the fallback. Refuse the save if a document-level retained copy cannot be cleared by replacing a page. |
| Attachments, associated files and file specifications with embedded data | Treat the embedded contents as opaque on a whiteout save. Use the fallback if page-owned and refuse the save while a document-level embedded file remains. |
| Unclassified streams | Treat as opaque. A page-owned stream triggers fallback. A retained document-level stream blocks saving. |
| Prior revisions and orphaned objects | Write a new non-incremental file with garbage collection before the final audit. |

The verifier checks extractable text, PDF strings, decoded payloads and known image fingerprints. These checks
cannot establish that arbitrary transformed copies, such as a separately re-rendered image or an encoded payload
inside another format, depict or encode the same underlying content.

### Save (`core/save.py`, `core/fsutil.py`)
```python
class SaveError(Exception): key: str      # "save.failed" | "save.verify" | "save.same_file"
def default_save_name(document) -> Path   # <dir>/<stem>_signed.pdf; no path -> suggested_path, else ~/document.pdf
def save_pdf(data: bytes, target: Path, *, source: Path | None, expected_pages: int, overwrite: bool) -> None
def verify_pdf(path: Path, expected_pages: int) -> None   # opens with PyMuPDF; page count equal; needs_pass False; is_encrypted False
```
`atomic_write_bytes(target, data, *, mode=None, verify: Callable[[Path], None] | None = None)`: new optional
`verify` is called on the fsynced temp file BEFORE `os.replace`; any exception removes the temp file and leaves the
target as it was. Temp name stays `.<name>.<random>.tmp` in the same directory (documented). Existing callers
(settings) are unchanged.
`save_pdf` rules: if `overwrite` is False and `target` resolves to the same file as `source` (same path after
`resolve()`, or `os.path.samefile` when both exist) -> `SaveError("save.same_file")`, nothing written; any OSError,
pymupdf error or verify failure -> `SaveError` and the target is untouched. Success = verified file in place.

### UI behaviour (summary of contracts)
Toolbar (existing slot `tool_slot`): Text, Date, Check, Cross, Whiteout as exclusive checkable actions (no
Signature/Initials/Form buttons), then a size spin box (4..200, default 14) and a colour combo (Black, Dark
blue); Save and Save as buttons next to Open. Menus: File gets Save (Ctrl+S) and Save as (Ctrl+Shift+S); Edit gets
Undo/Redo; a new Page menu gets Rotate left (Ctrl+Shift+L), Rotate right (Ctrl+Shift+R), Delete page (no
shortcut). Tools are single-shot: after placing one item the tool returns to Select; Esc cancels the tool or
clears the selection.
| Action | Behaviour |
|---|---|
| Text tool, click on a page | item at the click (frame left edge at the click x, vertically centred on the click y, clamped inside the page), `turn` = page rotation, inline editor opens; Enter inserts a line, Ctrl+Enter or clicking outside commits, Esc cancels; an empty commit removes the item and pushes nothing |
| Date tool, click | item with `format_date(today, settings.date_format, language)` at the click, no editor |
| Check / Cross, click | 18 pt square centred on the click, clamped |
| Whiteout, press-drag-release | rectangle between press and release, min 4 x 4 pt, clamped; a click without drag creates nothing |
| Select (no tool), click an item | selects it (handles at the 4 corners, 8 screen px regardless of zoom); click elsewhere deselects |
| Drag item body | moves, clamped so the rect stays inside the page; one `ChangeItem` on release |
| Drag a corner | WHITEOUT: free corner resize (min 4 pt). TEXT/DATE/CHECK/CROSS: uniform scale about the opposite corner; scale = projection of the pointer (from the fixed corner) on the diagonal / diagonal length; text `size` is scaled and clamped to 4..200, check/cross side to 6..400 pt; clamped inside the page |
| Double click TEXT/DATE | inline editor with the current text; commit pushes `ChangeItem` only if the text changed; empty commit on an existing item is ignored (use Delete) |
| Delete key | removes all selected items (one `RemoveItems`) |
| Size spin / colour combo with a text item selected | `ChangeItem` on all selected text-like items; with none selected, only the defaults for new items change (not persisted) |
The inline editor is a `QGraphicsTextItem` child of the overlay item (so it inherits the page rotation and zoom),
plain text, font family from `QFontDatabase.addApplicationFont(overlay_font_path())` (the bundled file, not a
system font), pixel size 100 with `setScale(size/100)` so the size is fractional and DPI independent. Static text
is painted as a `QPainterPath` from the same font, scaled the same way, so view and baked output match.
Overlay items are children of their `PageItem` (they move with the page; coordinates are display points).
`PageView.reload_layout()` rebuilds the strip (page items, scene rect, positions) from `document.order`/
geometry keeping zoom mode and the current page, clears the render cache, and re-creates overlay graphics from the
model; it is called after rotate, delete and their undo/redo. `set_document` also rebuilds the overlay graphics.
The window title gets a `*`-style marker (`title_modified`) when `not undo_stack.isClean()`. Edits are possible
only while a document is open.

### Saving flow (`ui/save_actions.py`)
- Commit any open inline editor first.
- *Save as*: `QFileDialog.getSaveFileName` (non-native like Open, overwrite confirmation of the dialog is NOT
  disabled), start path `default_save_name`, `.pdf` appended when missing. Bake, `save_pdf(..., overwrite=False)`.
  A `same_file` error shows `save.same_file` and reopens the dialog.
- *Save*: no path -> behaves as Save as. Otherwise a confirmation box (default button No) "Overwrite {name}? Items
  become part of the page and cannot be moved afterwards." plus, when `was_encrypted`, "The saved file will not
  have a password or restrictions." Then bake and `save_pdf(..., overwrite=True)`; the verify hook runs before the
  replace.
- Success: reload the saved file with `PdfDocument.open` (no password, it has none), keep the current page and zoom,
  clear overlay and undo stack (`setClean`), update title and recent files, status message `save.done`.
  Reload failure after a verified write: the file is saved, show `save.reload_failed`, keep the old document
  open and still dirty (its edits are not lost, saving again is safe: same bytes).
- Failure (`SaveError`): translated message box, the document, edits and undo stack unchanged, target unchanged.
- Save is enabled only when the stack is dirty or the document has no path; Save as whenever a document is open.
- *Unsaved changes* (`confirm_discard()`): shown on close, and in `open_pdf` (menu, recent, drop; CLI at start has
  no document so no prompt) after the new path is chosen and before it is read: buttons Save / Discard / Cancel.
  Save runs the Save flow; if it fails or is cancelled the action is cancelled. Discard continues. If the new
  file then fails to open, the old document (still with its edits) stays. Cancel keeps everything.
- A dropped file that is not a PDF or several files behave as in task 1; the prompt is shown only for the file
  that will actually be opened.

### Page operations (`ui/page_actions.py`, `core/pageops.py`)
- Targets: the selected thumbnails if the thumbnail selection is non-empty, otherwise the current page. Selection
  rule: clicking a thumbnail selects it (Ctrl/Shift extend); strip scrolling (`page_changed`) collapses the
  selection to the current page, except while handling a thumbnail click (guard flag). So after scrolling, the
  menu always acts on what the user sees as current; multi-selection acts until the next scroll/click.
- Thumbnail context menu: if the row under the cursor is not selected it becomes the only selection; menu = Rotate
  left, Rotate right, Delete (the same `QAction` objects as the Page menu).
- Rotate: `RotatePages` pushes one command; per page `new = (old +- 90) % 360` through `PdfDocument.rotate`; items are
  untouched (canonical), so they keep their place on the page content; `reload_layout()`, thumbnails reset.
- Delete: refuse deleting all remaining pages (message `page.keep_one`, nothing changes). If any target page
  has items: confirmation `page.delete_with_items` (count of pages and items), default No. `DeletePages` hides the
  pages (the items stay in the model, are not drawn and not baked); undo restores pages and items.
- Saved to the file by the bake step (`select(order)` and rotations), tested by re-opening.

### Passwords (`ui/password_dialog.py`, `MainWindow.open_pdf`)
Loop: `password = None`; `PdfDocument.open(path, password)`; on `PdfPasswordError` ask with
`QInputDialog.getText(..., echo=QLineEdit.Password)` (title/label translated; label differs when `wrong`);
Cancel or empty-and-cancel -> return False, previous document stays; other `PdfOpenError` -> the task-1 error box.
The variable is rebound to `None` when the loop ends. The password is never written to settings, recent files,
logs, exception messages, window titles or the undo stack; log lines may say only "password required/wrong".
Recent files store only the path. Permission-only PDFs (`needs_pass` False) open without any prompt; saving
always bakes with `PDF_ENCRYPT_NONE`, so the result has no `/Encrypt` and no restrictions.

## Behaviour on failure
- Save: see Saving flow. A crash or kill mid-write leaves at most `.<name>.<random>.tmp` beside the target; the
  target itself is only ever replaced by a verified complete file via `os.replace`. Saving twice with the same
  state writes identical content (apart from PDF IDs) and never corrupts.
- Bake failure (any PyMuPDF exception): `SaveError("save.failed")`, log the exception type only (no document text,
  no path beyond the file name), the document stays as it is.
- Unsupported characters are removed with a message, never rendered as boxes.
- Wrong password loops; cancel keeps the document; corrupted/truncated PDFs keep the task-1 error box.
- Rotate/delete/undo errors from PyMuPDF (`RuntimeError`) abort that command, leave model and document unchanged
  and show `page.failed`.
- Deleting a page with items without confirming changes nothing. Undo after save is not possible (stack cleared).
- Window close with a failed Save keeps the window open.
- Replacing a file that PyMuPDF has open: on POSIX the old inode stays readable; the bake works from
  `export_bytes()` in memory, so it never reads the target after writing. (Windows behaviour is task 6.)

## Tests
Run: `QT_QPA_PLATFORM=offscreen python -m pytest -q`; the report must contain the real command and counts.
Files stay under 300 lines; tests are split by topic.

### 0. Thumbnail pixels (`tests/test_thumbnail_pixels.py`, helper `tests/thumbnail_probe.py`)
`QT_SCALE_FACTOR` is read when `QApplication` is created, so each device pixel ratio runs in a subprocess
(`subprocess.run([sys.executable, "tests/thumbnail_probe.py", ...], env=QT_SCALE_FACTOR=dpr, QT_QPA_PLATFORM=offscreen,
HOME=tmp)`) that prints JSON; the test parametrises dpr `1`, `1.5`, `2`. The probe opens a window with the 20-page
sample (portrait 420 x 620), `show()`, waits until the first thumbnail pixmap is cached, then for each step
grabs the panel (`thumbnails.grab()`) as an image in device pixels and measures the bounding box of "page" pixels in
the first cell's image box: pixels that differ from the list background colour (`palette.base()`), found by
scanning the rows `[cell_top, cell_top + edge*dpr]` only (the number label is below that). Because the page border is
drawn in `mid()`, a white page on a white background is still found. Steps and asserts:
1. panel width 260 px then 420 px: bbox height within 10% of `edge * dpr` (edge from `view.iconSize()`), bbox width within 10% of
   `edge*dpr*420/620`, bbox horizontally centred in the cell (+-2 px of `dpr`), and height(420) > height(260) + 20%;
2. after `F4` hide + show; after Ctrl+wheel up and down (event sent to the list viewport); after a window resize
   (1100x800 -> 900x600); after `larger_thumbnails`/`smaller_thumbnails`: same height/width property against the
   current `iconSize`;
3. the current row's highlight frame exists (pixels of `palette.highlight()` colour around the image box) and the
   number label region below the box has non-background pixels;
4. the panel is NOT blank: non-background area > 0 on every grab (the exact regression of task 1).
A landscape sample is added for step 1 (width within 10% of `edge*dpr`, height by aspect). Also a plain unit test
of `ThumbnailDelegate.sizeHint`/`paint` into a `QImage` at dpr 1 and 2 (no subprocess) as a fast guard.
The probe must FAIL on the pre-fix code (recorded in notes.md) and pass after.

### 1. Core models
`datefmt`: all five presets for 2026-11-28 (`2026-11-28`, `28.11.2026`, `11/28/2026`, `28 ноября 2026`,
`November 28, 2026`), single-digit days/months (`2026-01-05`, `5 января 2026`, `January 5, 2026`), custom `DD/MM/YY`,
`ДД/ММ/ГГ`, `YYYY.MM.DD`, `MMMM` in both languages, invalid (`""`, no token, 41 chars, unknown key -> iso).
`overlay`: frame/canonical round trip for the four rotations and the offset cropbox; text box size uses the
bundled font; `sanitize_text` (control chars, missing glyph, 500 chars and 20 lines, Cyrillic and newlines kept);
undo/redo of a multiline text edit; model add/remove/replace/ids;
`fonts` file exists, has Cyrillic glyphs, no `pymupdf.Font("helv")`/system lookup in `pdf_signer/` (source scan).
`undo`: for every command type (`AddItem`, `RemoveItems`, `ChangeItem` for move/resize/text/size/colour,
`RotatePages`, `DeletePages`): do, undo, redo -> model and document state equal at each step; undo twice in a row
is a no-op the second time; a gesture without change pushes nothing; clean state follows `setClean`.

### 2. Bake and save (acceptance, generated PDFs, re-opened with PyMuPDF)
For an unrotated page and a 90-degree page (and one 270 and one offset-cropbox page): add TEXT "Hello" (Latin),
TEXT "Привет, мир" (Cyrillic), DATE (`2026-11-28`), CHECK, CROSS and WHITEOUT over an existing word. Save, re-open:
- each text is extracted (`get_text("words")`), its word bbox, in displayed page coordinates, within 2 pt of the
  expected box computed from the model through the display conversion (x0, y0 and x1, y1 each within 2 pt; the
  baseline reference is the frame box from the text metrics), and the text is upright (word bboxes are wider than
  tall on the 90/270 pages too, i.e. the displayed orientation is horizontal). Also check every line of a
  three-line Latin and Cyrillic block on unrotated and 90-degree pages against the same 2 pt tolerance;
- the whiteout renders white away from new overlays; the original word is absent from extracted text and
  search, adjacent words on the same line remain extractable, and an item over the whiteout stays visible
  even if it was added before the whiteout;
- check and cross: rendered pixmap of the item rect has dark pixels forming the expected diagonal extents (bbox of
  dark pixels within 10% of the item rect) on every page rotation; drawings via `page.get_drawings()` lie inside
  the item rect +- 1 pt;
- fonts embedded: `page.get_fonts()` lists a font whose `extract_font(xref)` has non-empty bytes and name contains
  `DejaVu`; font embedded once for several items/pages (output size of a 3-page, 6-item file < 1.2 MB with
  full embedding, or a tighter bound if native subsetting is available);
- content stream of unrelated pages unchanged text-wise (`get_text()` equal to the source for a page without items).
Save as: source bytes (SHA-256) unchanged; default name `<stem>_signed.pdf`; target equal to source ->
`save.same_file`, nothing written; existing different target overwritten only through `overwrite=True` path of
the UI flow (UI test with a patched confirmation). Overwrite Save: result opens, items baked, mode bits of the
original kept, no `.tmp` left. Simulated failures with monkeypatch: `os.replace` raises; `verify` raises (page
count mismatch); `bake` raises; disk write raises `OSError` — in each case the target bytes are identical to
before, the directory listing equals the one before (the temp is removed), and a second
attempt after removing the fault succeeds. A hard-kill simulation (`atomic_write_bytes` interrupted after the temp
write by raising `KeyboardInterrupt` in the verify hook) leaves only a name matching `.<name>.*.tmp` or nothing.
Running Save as twice to the same target gives a valid file both times.
Rotate/delete: rotate pages left and right, delete a middle page, with and without items on it; save; re-open: page
count, `page.rotation` per page and per-page text order match; items on kept pages are in the right place after a
rotation (item stays at the same place on the page *content*: its word bbox equals the rotated image of the
pre-rotation canonical box, 2 pt); items of deleted pages are not in the file; undo before saving restores the
view state (page count, rotations, items).

### 3. Password
Generated with `doc.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="u", owner_pw="o")`:
- `PdfDocument.open(path)` raises `PdfPasswordError(wrong=False)`; with `"bad"` -> `wrong=True`; with `"u"` opens;
  the window flow with a patched ask function: wrong then right password opens it; Cancel on the first ask keeps the
  previous document; a second Cancel after a wrong password also keeps it;
- save as: re-open the result with PyMuPDF: `needs_pass` False, `is_encrypted` False, trailer has no `Encrypt`
  entry (`xref_get_key(-1, "Encrypt")` is null), `permissions` allow print/copy/modify; source file unchanged;
- password string is not found in `settings.json`, recent files, any captured log (`caplog`), nor in
  `repr`/`vars` of `PdfDocument` and the window;
- permission-only (`user_pw=""`, `owner_pw="o"`, restricted `permissions`): opens with no ask (ask function fails
  the test if called), saved result has no `Encrypt` and full permissions;
- overwrite Save of an encrypted original shows the extra "no password" sentence (UI test inspects the box text).

### 4. UI behaviour (pytest-qt, offscreen)
Tool placement per kind through real mouse events on the viewport at zoom 100% and 250%, and on the rotated page
(item `turn`, canonical rect, scene rect match the geometry functions); move, corner resize (free for whiteout,
uniform for others, clamped at the page edge), double click edit, Delete, size/colour combos; each followed by undo
and redo with model equality; handles keep 8 screen px at zoom 50%/400%; unsaved prompt on close, on open another
file, on drop (Save / Discard / Cancel each); Save disabled/enabled states; title marker; page menu and thumbnail
context menu with several selected thumbnails; delete confirmation only when items exist; cannot delete all
pages; selection collapse rule after scrolling. Toolbar has exactly the tool buttons Text, Date, Check, Cross,
Whiteout (no signature/initial/form buttons). i18n: key sets equal and every `tr("..")` key exists (existing
test), language switch updates the new menus/toolbar. File size test passes.

### 5. User checks (live, KDE/Wayland, his CV)
Step 1: thumbnails at several panel widths, Ctrl+wheel, hide/show, on his HiDPI screen. After step 6: put text in
Latin and Cyrillic, a date, a check, a cross, a whiteout on his CV; save as `..._signed.pdf`, open the result in
Okular/Firefox and compare positions and sizes; rotate and delete a page and save; open a password PDF and a
bank-style restricted PDF.

## Risks
- **Whiteout removes the text and images under it.** In rare PDFs, traces may remain: vector outlines
  (text converted to paths) that cross the Whiteout edge, document metadata strings that contain the
  covered word inside a longer value, and accessibility replacement text inside page streams.
  Test that the word under it is neither extractable nor searchable, the covered area renders white,
  adjacent words on the same line remain extractable, and overlays survive.
- **PyMuPDF rotated-page insert space** is the main technical risk; hence the single `to_insert_space` function and
  rotation tests on 90/270 and cropbox pages. If PyMuPDF behaves differently for `insert_text` and `draw_*`, the
  developer may handle them separately, but the observable result in Tests §2 is the contract.
- **Text width mismatch** between Qt (editor, painted path) and `pymupdf.Font.text_length`: the model uses the
  PyMuPDF metric as truth; the view paints the path from the same font and scales so that its width equals the
  model width (`setScale` on the path, not on the font), so no visible difference.
- **Memory**: `export_bytes` + bake keep the file twice in memory while saving; acceptable for personal use.
- **Password in memory** cannot be wiped in Python; it only lives in one local variable for the open call.
- **Font embedding.** Check native PyMuPDF 2.2 subsetting without fontTools. If available, subset once on save
  and tighten the output size test. Otherwise keep full embedding and record the result.
- `fsutil` still uses POSIX-only `O_DIRECTORY`/`fchmod`; unchanged here (task 6).
- Task 1 files may grow: `main_window.py` and `page_view.py` are near the limit, so new logic must go into the new
  helper modules, not into them.

## Ask first
Developer stops with `needs_human` before: adding any dependency (fontTools, pikepdf, ...), adding or changing
`settings.json` keys, storing the password anywhere, adding toolbar buttons beyond those listed, touching
install scripts or packaging, starting worker threads, changing `PageGeometry` or the
canonical convention, raising the 300-line limit, or finding that `/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf` or its licence text is
missing on the machine (then the font source is the user's decision, e.g. Noto Sans).

## Steps
1. **Part 0**: probe test first (must fail), bisect, `ThumbnailDelegate`, ListMode, model `pixmaps`/`PixmapRole`,
   `current_row`, adapt old test, new pixel tests, notes.md with the proven cause. Stop: live check by the user.
2. **Core models**: bundled font + licence + `THIRD_PARTY.md`, `core/fonts.py`, `core/datefmt.py`, `core/overlay.py`,
   `core/undo.py` item commands, tests (§1).
3. **Document page list and bake/save core**: `PdfDocument` order/rotate/delete/restore/export, `core/pageops.py`
   commands, `bake.py`, `save.py`, `fsutil` verify hook, tests §2 including rotation, cropbox, failures.
4. **Passwords**: `PdfPasswordError`, `open(path, password)`, `ui/password_dialog.py`, flow in `open_pdf`, tests §3.
5. **Items on the page (UI)**: `ui/overlay_items.py`, `text_editor.py`, `tools.py`, toolbar, `PageView.reload_layout`
   and key handling, Edit menu Undo/Redo, date settings widgets, strings, tests §4 (items, undo).
6. **Saving UI**: `ui/save_actions.py`, File menu items, unsaved prompts, reload after save, title marker, tests.
7. **Page operations UI**: Page menu, thumbnail context menu and selection rule, confirmations, tests.
8. **Finish**: full test run, file-size check, strings check, update `notes.md` with real commands/outputs and the
   manual checks list for the user.
