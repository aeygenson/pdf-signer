# Task 020: select and copy text and areas (plan item 15)

User decisions (2026-12-03): text selection is the default mouse mode (no tool armed); Ctrl+C / Cmd+C and a
context menu "Copy" copy plain text; a new tool "Select area" copies a page area as an image, "as on screen,
sharp" (unsaved overlays drawn, about 300 dpi, bounded pixels); text under a whiteout is NOT copied; scans give
no text but the area tool works; ru/en, light/dark, rotated pages, any zoom. No new dependency.

## Goal

Drag over page text to select and highlight it (across lines and up to 10 pages), double-click selects a word,
Ctrl+C or context menu "Copy" puts it on the clipboard as `text/plain`. The tool "Select area" (toolbar button,
Edit menu, `Ctrl+Shift+C`) drags a rectangle on one page and copies it as `image/png` at about 300 dpi with the
added, not yet saved overlays drawn in. Overlay dragging and form editing keep priority.

## Out of scope

OCR; selecting text inside images; triple-click, select all, autoscroll while dragging; right-to-left or
vertical reading order beyond what MuPDF returns; X11 PRIMARY selection; rich text/HTML/URL clipboard formats;
copying form-field widget text; text hidden by opaque shapes (only user whiteouts count, like export); changes
to save, bake, export, undo or `Kind`; stored data or settings.

## Decisions

1. **Reading order = MuPDF order** (blocks, lines, chars as extracted, stream order); one `"\n"` between lines
   and blocks, one `"\n"` between pages. Characters are kept exactly (no trimming); NUL, C0 controls except
   `\t`, lone surrogates, U+FFFE/U+FFFF and non-finite boxes are dropped at extraction.
2. **Area image is not dark-inverted** (dark-pages mode is a viewing aid); paper colours. Selection outlines,
   handles, form and search highlights are not drawn. The tool disarms after one copy, like the other tools.
3. **Whiteout rule = export rule**: a character whose box overlaps a whiteout rectangle of its page
   (`OverlayItem.rect`, canonical space) is neither highlighted nor copied; a line left with no visible
   character gives no line. Evaluated at highlight and copy time, so undo/redo of a whiteout takes effect.
4. **Hit-testing in canonical space** (same space as links and search): scene point -> `page.mapFromScene` ->
   `PageGeometry.to_canonical`. Zoom only enters the pixel tolerance (`3 / zoom` pt). Rotation is handled by
   the geometry; text boxes from MuPDF are canonical like `search_for`/`covered_text`.

## Changes

New `pdf_signer/core/pagetext.py` (no Qt), `core/area.py` (no Qt); new UI files `ui/text_selection.py`,
`ui/selection_layer.py`, `ui/area_tool.py`, `ui/area_render.py`, `ui/page_input.py`, `ui/copy_actions.py`;
`strings/copy_en.py`, `strings/copy_ru.py`; `resources/icons/select-area.svg`, `copy.svg` (our own drawings,
24x24, `stroke="currentColor"`, stroke 2, round caps like the existing icons; noted as own work in
`SOURCE.txt`). Every file <= 300 lines; test node IDs <= 200 characters.

Changed files (small edits):
- `ui/page_view.py` is at 299 lines: first move `fit`, `zoom_by`, `_set_zoom` bodies to a new `ui/page_zoom.py`
  (functions taking the view, like `page_visibility.py`), no behaviour change. Then `PageView` gets
  `selection: TextSelection | None`, `area: AreaTool | None` (set by `Editing`, like `overlay`), mouse/key/
  context handlers delegate to `page_input`, `viewport_changed` calls `selection.refresh()`, `set_document`
  calls `selection.forget()` after `scene().clear()`, `changeEvent` repaints on palette change.
- `ui/main_window.py` is at 300 lines: NOT touched. `ui/editing.py`: creates `TextSelection`, `AreaTool`,
  `CopyActions`; `Editing.clear()` calls `selection.clear()`; `retranslate()` calls `copy_actions.retranslate()`.
- `ui/tools.py`: action `tool.area` (checkable, in the existing `ExclusiveOptional` group, inserted after the
  whiteout button), flag `area: bool` (`kind` stays `None`); `activate(...)` and `clear_tool()` reset it and
  unset the viewport cursor; arming sets `CrossCursor`, calls `finish_edits()` and `selection.clear()`;
  `retranslate()` sets tooltip/status tip `area.description`.
- `ui/overlay_items.py`: split `OverlayGraphic.paint` into `draw(painter)` (content only, no selection
  outline) and `paint` (= `draw` + outline). No visible change on screen.
- `ui/page_item.py`: hover shows `IBeamCursor` over text (link hand cursor wins) only when no tool/area is
  armed; the text comes from the page cache (decision in Extraction).
- `ui/shortcuts.py`: `"copy": QKeySequence.StandardKey.Copy`. `core/document.py`: `page_text(index)`.
- `ui/icons.py`: `"copy": "copy"`, `"tool.area": "select-area"` (`tests/test_icons.py` requires every action
  key in `ICON_FILES` and every svg listed); `bundle_build.py` already bundles `ICON_FILES`.
- `strings/en.py`, `ru.py` are at 294 lines: add at the end only `from .copy_en import STRINGS as _COPY` (top)
  and `STRINGS.update(_COPY)`; tests keep reading `en.STRINGS`/`ru.STRINGS`.
- Docs: `docs/acceptance.md` rows "Text copy (3.1)" and "Area copy (3.3)" plus live-check lines;
  `docs/architecture.md` module table row (task 20). `tests/ci_screenshots.py` (or a new
  `tests/ci_screenshots_copy.py` if it would pass 300 lines): `text-selection` and `area-tool`, light and dark.

## Interfaces

`core/pagetext.py` (constants read at call time so tests can patch): `MAX_CHARS = 100_000`,
`MAX_LINES = 20_000`; `Rect` from `core/geometry`.
```python
class TextStatus(StrEnum): OK, EMPTY, TOO_MUCH, FAILED
@dataclass(frozen=True, slots=True) class TextLine: start: int; end: int; bbox: Rect; direction: tuple[float, float]
@dataclass(frozen=True, slots=True) class TextRun: line: int; start: int; end: int; bbox: Rect
@dataclass(frozen=True, slots=True)
class PageText:  # text[line.start:line.end] is a line; text[line.end] == "\n" (not after the last line)
    status: TextStatus; text: str; boxes: array.array  # 'f', 4 floats per char; lines: tuple[TextLine, ...]
    def caret_at(self, x: float, y: float, tolerance: float | None) -> int | None
    def word_at(self, x: float, y: float, tolerance: float) -> tuple[int, int] | None
    def runs(self, start: int, end: int, covered: Sequence[Rect]) -> list[TextRun]
    def copy_text(self, start: int, end: int, covered: Sequence[Rect]) -> str
def read_page_text(page: pymupdf.Page) -> PageText   # never raises for MuPDF/Value/Runtime/Memory errors
```
`caret_at`: carets are positions 0..len(text) between characters. Pick the line whose bbox, grown by
`tolerance`, holds the point (smallest distance, then smallest area); `tolerance=None` (dragging) takes the
nearest line anywhere on the page. In the line, project the point and each character's box centre on
`direction`, take the nearest character, then the caret before it, or after it if the point is past its
centre. Returns `None` when `tolerance` is given and no line is near. `word_at`: character under the point
and the maximal run of `str.isalnum() or "_"` around it on that line (Latin and Cyrillic); a punctuation
character selects itself; whitespace or no hit gives `None`. `runs` returns maximal visible runs of
`[start, end)` per line, a character being hidden when its box overlaps a `covered` rectangle (strict overlap;
lines whose bbox misses every rectangle skip the per-character test). `copy_text` joins the runs of one line
directly and different lines with `"\n"`.

`read_page_text`: `tp = page.get_textpage(flags=F)` with
`F = TEXTFLAGS_RAWDICT & ~(TEXT_PRESERVE_IMAGES | TEXT_PRESERVE_LIGATURES)` (ligatures become letters). If
`len(tp.extractText()) > MAX_CHARS` -> `TOO_MUCH` without building the dict; then `tp.extractRAWDICT()`; more
than `MAX_LINES` lines or `MAX_CHARS` characters -> `TOO_MUCH`; no characters -> `EMPTY`. Per line one
`TextLine` (`direction` from the line's `dir`, `(1, 0)` if not finite or zero). Errors
(`pymupdf.mupdf.FzErrorBase`, `RuntimeError`, `ValueError`, `MemoryError`) -> `FAILED`.

`core/area.py`: `TARGET_DPI = 300`, `MAX_PIXELS = 25_000_000`, `MAX_EDGE = 12_000`;
`AreaSize(scale: float, width: int, height: int, capped: bool)`;
`area_size(width_pt, height_pt) -> AreaSize`: `scale = min(300/72, sqrt(MAX_PIXELS/(w*h)), MAX_EDGE/max(w, h))`,
`width = max(1, ceil(w*scale))`, same for height, `capped = scale < 300/72`. Non-finite or `<= 0` input ->
`ValueError`. A 25 MP image is about 100 MB as RGB32 (peak about 280 MB with the MuPDF pixmap, the QImage copy
and the PNG); a full A4 page at 300 dpi is 8.7 MP, A3 17.4 MP, A2 and bigger are reduced (A2 about 255 dpi).

`ui/text_selection.py` `TextSelection(window)`: state `anchor`/`focus: Caret(page: int, pos: int)` (display
page index), `dragging`, `press_point`, LRU cache `OrderedDict[int, PageText]` of at most 8 pages, `layers:
dict[int, SelectionLayer]`, `hinted: set[int]`. Methods: `press(event)` (start point and anchor caret, clears the
old selection; for a page without text shows the hint once per page: `select.no_text`, `select.too_much`,
`select.failed`), `move(event) -> bool` (after `QApplication.startDragDistance()`; True consumes), `release(event) ->
bool` (True when it was a drag; then the pressed link of that page is dropped so selecting link text does not
follow it), `double_click(event) -> bool`, `clear()`, `forget()` (drop references only), `refresh()` (repaint
layers of `nearby_pages()`), `invalidate()`, `has_selection() -> bool`, `selected_text() -> str`,
`copy() -> bool`, `set_range(a, b)` (seam for tests/screenshots). The focus page is the page under the pointer,
else the nearest of `nearby_pages()`; the focus is clamped to at most 10 pages from the anchor
(`select.span_limit`). Selection `[lo, hi)` by `(page, pos)`: first page from `lo.pos`, last page to `hi.pos`,
middle pages whole. `copy()` reads every page of the range (cache or fresh), applies the whiteouts of
`OverlayModel.items_on(source)` of kind `WHITEOUT`, and if the result is empty leaves the clipboard unchanged;
else `QMimeData` with `setText` only. `undo_stack.indexChanged` -> `refresh()` and, if the document has form
fields, `invalidate()` (form values are written into the live document).
`ui/selection_layer.py`: `SelectionLayer(QGraphicsObject)`, child of a `PageItem`, z 35, no mouse, fills runs
(canonical -> `rect_to_display`) with the palette `Highlight` colour at alpha 90.

`ui/area_tool.py` `AreaTool(window)`: `press/move/release/cancel`, rubber band = dashed cosmetic
`QGraphicsRectItem` child of the page (z 36, palette `Highlight`). Press on a page starts at the clamped
page-local point; release with both sides >= 4 pt calls `copy_area(page_index, rect)`, else message
`area.too_small` and the tool stays armed. Right button, no page under the pointer: ignored.
`ui/area_render.py`: `render_area(view, index, rect) -> RenderedArea(image: QImage, capped: bool, dpi: int)`:
`area_size`; snap `rect` outward to the pixel grid (`floor(x*s)/s`, `ceil`); `document.render(index, s,
dark=False, clip=snapped)`; convert to `Format_RGB32`; `QPainter` (antialiasing, smooth pixmap), transform
`scale(image.width/snapped.width, image.height/snapped.height) * translate(-x0, -y0)` using the measured size;
for each `OverlayGraphic` in `page.childItems()` (screen stacking order) set `graphic.itemTransform(page)[0]`
and call `graphic.draw(painter)`. Whiteouts paint white over the page raster, so covered page pixels are
covered in the image as on screen. `copy_area`: `finish_edits()` first (false -> abort); wait cursor;
`QMimeData.setData("image/png", png)` plus `setImageData(image)` (Windows/macOS convert to their native image
formats; the PNG entry makes `image/png` readable on X11 and in tests); status `area.copied` or
`area.copied_capped`; any failure (render, null image, PNG save) -> `area.failed`, clipboard unchanged. The
rendering runs on the GUI thread (PyMuPDF rule of task 19); one render of at most 25 MP, wait cursor, no
event-loop reentry.

`ui/page_input.py`: `route_press/move/release/double_click/key/context(view, event)`. Press (left button):
1. area armed -> `area.press`, consume. 2. `selection.clear()`. 3. `overlay.press` (armed tools, overlay drag and
resize win) -> consumed as now (forms `finish()` as now). 4. else `forms.press` (a hit field edits, as now).
5. else, if no tool armed and neither the overlay editor nor a form editor is open: `selection.press`, then the
normal `super().mousePressEvent` so a pressed link still activates on a click. Move: area, overlay, then
selection (`True` consumes), else super. Release: area, overlay, selection, else super. Double click: overlay
text edit first, then `selection.double_click`. Key: `Esc` -> `area.cancel()` if dragging, `selection.clear()`,
then the existing chain (overlay disarms tools); other keys as now. Context (`contextMenuEvent`): unless an
overlay editor is open, `build_context_menu(window)` -> `QMenu` with the shared QActions `copy` and `tool.area`
(Copy disabled without a selection); the selection is not changed by a right click.
`ui/copy_actions.py` `CopyActions(window)`: action `copy` (shortcut via `sequences("copy", ())`, disabled while
`not selection.has_selection()`, handler `selection.copy()`), Edit menu: separator, Copy, Select area
(`tool.area`, `Ctrl+Shift+C`; unused by any other action; signature hotkeys are unmodified digits), status text
`select.copied`. `retranslate()` refreshes enabled state. Ctrl+C with no selection: the action is disabled, so
nothing happens and the clipboard is untouched. While an overlay/form editor or the search bar has focus, the
widget's own Ctrl+C works (the page selection is cleared on every press, and Qt gives `ShortcutOverride` for
Copy to line edits first); a test proves it for the search bar.

Strings (ru and en, same keys and placeholders): `copy`, `tool.area`, `area.description`, `area.copied`
({width}, {height}), `area.copied_capped` ({width}, {height}, {dpi}), `area.too_small`, `area.failed`,
`select.copied`, `select.no_text` (also names the Select area tool), `select.too_much`, `select.failed`,
`select.span_limit` ({pages}).

## Extraction, cache and limits (hostile PDFs)

- The GUI thread lazily extracts one page on eligible hover or press. It caches all results (including
  `EMPTY`, `TOO_MUCH`, `FAILED`) in an 8-page LRU, about 2 MB per page (100,000 chars * 16 bytes plus text).
  `forget()` drops the cache with the layout, `invalidate()` after form changes, and `Editing.clear()` on close.
  Clearing the selection keeps the cache. Hover over overlays or with an armed tool skips extraction.
- `TOO_MUCH` (> 100,000 characters or > 20,000 lines): not selectable, message; the area tool still works.
- Hit-testing is linear in lines (<= 20,000) and in characters of one line (<= 100,000) per mouse event.
- Selection spans at most 10 pages; the copied text is at most 1,000,000 characters.
- One MuPDF call (`get_textpage`, render) cannot be interrupted; a huge or hostile page can freeze the window
  for that call. This is the same accepted residual risk as `find_tables`/`bake` (task 19) and Save.
- Nothing from the PDF is a path or a command; clipboard text is cleaned data; no HTML; text and image are
  never logged (guidelines: no document contents in logs).

## Behaviour on failure

Extraction error -> `FAILED`, message once per page, no selection, viewer unaffected. Area render, PNG or
`finish_edits` failure -> `area.failed`/abort, clipboard unchanged. Copy twice gives the same clipboard. Page
rotate/delete or a new document -> selection cleared (layout rebuilt). Closing the document with an armed area
tool or open drag: `Editing.clear()` resets both. Nothing is written to disk; undo stack and `isClean()` are
untouched.

## Tests

`tests/test_pagetext.py` (core, `tests/test_area.py`): exact text of several lines Latin and Cyrillic in
reading order; ligature "fi"; NUL/controls dropped; `caret_at` before/after a character and below/above a line;
`word_at` Latin and Cyrillic, punctuation, space; whiteout (partial overlap hides a character, whole line gives no
line); scan (empty page) -> `EMPTY`; `MAX_CHARS`/`MAX_LINES` patched small -> `TOO_MUCH`; a page raising ->
`FAILED`; rotations 90/180/270 and a cropbox offset: boxes equal `search_for` rect of a known word;
`area_size` (300 dpi, tiny, pixel cap, edge cap, invalid input).
`tests/test_text_select_ui.py`: with `QTest` mouse events on the viewport at zoom 1 and 2.5, on a rotated page:
drag across lines then `copy` action and `Ctrl+C` give the exact text (Latin and Cyrillic) in the clipboard; two
pages; double-click word; Esc and a click elsewhere clear; Ctrl+C with nothing selected keeps a sentinel
clipboard; Copy disabled and enabled; overlay drag (check mark, text) moves the overlay and starts no
selection; form text field click opens its editor and clears the selection; whiteout text not copied and not
highlighted, copied again after undo; scan page: no selection, hint in ru and en, area tool works; link click
still follows, dragging over link text does not; search bar Ctrl+C; palette change repaints; context menu
contents; i18n parity test and icon test pass with the new keys; no two actions share a shortcut.
`tests/test_area_tool_ui.py`: arm via action, drag, `image/png` decodes to size `ceil(w*300/72)` (+-1 px) at
zoom 0.5 and 3; pixels of an unsaved whiteout and of a mark/text overlay are present, a selected overlay's
outline is not; rotated page orientation; dark-pages setting does not invert; capped huge page (14400 pt, and
`MAX_PIXELS` patched) stays within the caps and says `area.copied_capped`; too small area; Esc mid-drag cancels
and disarms; tool exclusive with Whiteout; `finish_edits` commits an open text draft before copying; render
failure -> `area.failed`, sentinel clipboard kept.
Screenshots from CI (light and dark): text selection and area tool with rubber band. Built-app smoke tests stay
green; a check of at most a few lines (read a tiny PDF page text in the frozen app) is optional; more than
that -> `needs_human`.
User check (live): select and copy text in a real PDF and paste into a text editor; copy an area with a
signature and paste into an image editor; open on Windows and macOS.

## Risks

- MuPDF text coordinates are assumed canonical like `search_for`; the rotation and cropbox tests prove it.
- Order is stream order: multi-column or oddly generated PDFs may copy in a surprising order.
- Large pixel images stay on the clipboard (up to about 130 MB) until replaced.
- Whiteout is a visual cover, not redaction: only text under user whiteouts is skipped; text hidden by other
  means can still be selected. A split-second race with the user's own action is a documented residual risk.
- Shortcut-vs-widget Ctrl+C is platform behaviour; the search-bar test guards Linux, CI covers the rest.

## Ask first (developer stops with `needs_human`)

A new dependency; changes to `Kind`, save/bake/export, `.github/workflows`, stored settings; moving PyMuPDF
off the GUI thread; touching `ui/main_window.py` beyond what fits in 300 lines; a different shortcut.

## Steps (one developer round)

1. `core/pagetext.py`, `core/area.py`, `PdfDocument.page_text`; tests for them.
2. Split `page_view.py` (zoom module), `page_input.py`, `TextSelection`, `SelectionLayer`, `CopyActions`,
   shortcut, strings, `copy.svg`; text UI tests.
3. `Tools` area action, `AreaTool`, `area_render`, `OverlayGraphic.draw`, icon, strings; area UI tests.
4. Docs rows, screenshots, built-app check; full suite, ruff and mypy clean on Linux; the orchestrator pushes.
