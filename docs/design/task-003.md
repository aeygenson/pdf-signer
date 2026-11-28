# task-003: signature library, typed and from-scan signatures, placing and saving them

Contracts: `docs/design.md` 3.4, 3.5, 5, 8, 8a; `docs/architecture.md` (A§2 row 3, A§3, A§5, A§8, A§11).
Built on task 1 and 2 (overlay model, undo stack, bake/save pipeline, whiteout audit, settings); none of that is
restructured. Only additions and the small hooks listed under Changes.

## Goal
The user and his wife keep a small library of signatures and initials ("Я", "Жена", more people possible). Each item
is made either by typing a name in a handwriting font (live preview, Latin or Cyrillic) or by cutting a signature out
of a scan or photo of a signed sheet (paper and shadows become transparent). A "Signature" toolbar menu (and
hotkeys 1-4) puts an item on the page like any other overlay item (move, uniform resize, delete, undo, rotated pages).
Save and Save as bake it into the page as a transparent image: no white box, sharp in print.

## Out of scope
Drawing with the mouse; cryptographic signatures; form fields (task 4); Windows/macOS code (task 6); a password for
the library; import/export of the library; copying scan sheets into the library (only the cut-out PNGs are stored);
editing the image of an existing item (delete and create again; only the label, person, order and hotkey change);
rotating a placed signature by an arbitrary angle; multi-page TIFF page choice (first page only); new runtime
dependencies (numpy, Pillow, fontTools: see Ask first); new keys in `settings.json`; a separate "Initials" toolbar
button (one "Signature" menu lists both kinds, decision below); worker threads; touching install scripts.

## Decisions (short, with reasons)
1. **One toolbar menu "Signature ▾"** (task text), listing per person the signatures and then the initials. Design
   4 sketches two buttons; one menu is what the task asks for and it is simpler. Kind is shown by a small label.
2. **Hotkeys belong to the library item** (`hotkey` field in `library.json`), edited in the Manage dialog, not in
   `settings.json`. Reason: a hotkey means "this item", the library already persists, and `settings.json` stays
   unchanged (task 2 forbade new keys; no migration). Defaults: first signature of "Я" = `1`, its first initials =
   `2`, same for "Жена" = `3`, `4`. Allowed keys: `1`-`9`, `0`, no modifiers. One key belongs to at most one item;
   assigning a taken key moves it.
3. **Render typed text with PyMuPDF, not Qt.** The glyph test (`pymupdf.Font.has_glyph`) and the rendering are then
   the same engine on every OS, and no Qt font fallback can paint a box or a foreign glyph. Qt is used only to
   display and to write the final PNG.
4. **One ink colour per item.** A PNG is always "constant ink colour + alpha plane" (both for typed and for scan).
   "Keep colour" means: the dominant pen colour of the selection (mean of the strongest ink pixels). "Black" and "Dark
   blue" use `COLORS` from `core/overlay.py` (black `(0,0,0)`, blue `(0.04,0.13,0.45)`). Reasons: no light halo at
   soft edges (the paper colour never leaks into edge pixels), the preview equals the saved file, and every step is
   a C-speed byte operation. Limit, stated to the user in the dialog hint: one pen colour per cut-out item; a selection
   with two pen colours gets the dominant one (cut them as two items).
5. **Library images are copied into the open document's overlay model at placement time** (`OverlayModel.images`).
   So deleting a library item while its placed copies are still unsaved cannot break Save or undo.

## Changes

### New package `pdf_signer/library/` (QtCore/QtGui only, no widgets, headless)
| File | Content |
|---|---|
| `model.py` | `Person`, `LibraryItem`, `LibraryError`, JSON validation (`parse_library`), constants |
| `store.py` | `Library(QObject)`: load, mutations, PNG IO, hotkeys, permissions |
| `hand_fonts.py` | registry of the bundled fonts, glyph coverage from the files, `fonts_for(text)` |
| `imaging.py` | `make_png(alpha, w, h, rgb)`, `alpha_bbox`, `crop_alpha`, `rescale_alpha`, `png_info` (size/alpha checks) |
| `render_typed.py` | `render_typed(text, font, color, *, width)` |
| `scan_source.py` | `load_sheet(path, page=0)`: PNG/JPG/TIFF/PDF page to `QImage`, limits |
| `from_scan.py` | `Cutout` (rotated crop + ink strength), `cut_png(...)` |
All files below 300 lines; split further by responsibility if needed.

### New resources
`pdf_signer/resources/fonts/handwriting/<Family>/<file>.ttf` and `OFL.txt` in the same folder (one folder per
family, the licence text exactly as in the Google Fonts repository folder). `pyproject.toml` package-data already
covers `resources/**/*`; the developer verifies the files are in a built wheel/`pip install .` tree (test lists them
through `importlib.resources`/`Path`, not from the source checkout only).
`THIRD_PARTY.md`: replace the "scheduled for task 4" paragraph by one row per family: family, file, source folder in
`github.com/google/fonts` (`ofl/<dir>`), licence "SIL OFL 1.1", reserved font name notes if the file's OFL header has any.

### New `ui/`
| File | Content |
|---|---|
| `signature_menu.py` | toolbar `QToolButton` "Signature ▾" + `QMenu`; rebuilt on `library.changed` and `retranslate` |
| `signature_paint.py` | `ThumbCache`, `paint_tile()`: thumbnail on a white rounded tile (dark ink is visible in dark theme) |
| `signature_tool.py` | arming, hotkeys, default size and placement (`SignatureTool`) |
| `library_dialog.py`, `library_people.py` | Manage dialog (people list, items list, buttons, hotkey combo) |
| `typed_dialog.py` | "Type" dialog with font list and live previews |
| `scan_dialog.py`, `scan_view.py`, `scan_preview.py` | "From image" dialog, selection canvas, checkerboard/white preview |

### Changed existing code (minimal hooks; the near-limit files get no new logic)
- `core/overlay.py` (120 lines): `Kind.SIGNATURE = "signature"`; `OverlayItem.image: str = ""`; `OverlayModel.images:
  dict[str, bytes]`, `register_image(image_id, png)`; `clear()` also empties `images`; `_validate`: SIGNATURE needs
  `image` matching `^[0-9a-z_]{1,40}$` and present in `images`, empty `text`; other kinds need `image == ""`.
- `core/bake.py` (178 lines): `bake(..., images: Mapping[str, bytes] | None = None)`; `_bake_page` calls
  `bake_image.insert_signature(...)` for SIGNATURE. The image code lives in new `core/bake_image.py`.
- `core/fsutil.py` (47 lines): `ensure_private_dir(path)` (mkdir `0o700`, `chmod 0o700`, no-op for chmod when the
  OS has no POSIX modes; swallow `OSError` from chmod with a warning). Only place that sets directory modes.
- `ui/tools.py` (114): the `for kind in Kind` loop that creates toolbar buttons becomes `for kind in TOOL_KINDS`
  where `TOOL_KINDS = (TEXT, DATE, CHECK, CROSS, WHITEOUT)` (without this change a "tool.signature" button appears).
  New `arm_signature(image_id)` and attribute `signature_id`; `clear_tool` resets it.
- `ui/overlay_interaction.py` (265): in `press`, `Kind.SIGNATURE` goes to `SignatureTool.place` (one branch); in `key`,
  one call `if self.signatures.hotkey(event): return True` before Escape/Delete handling. No other logic added.
- `ui/overlay_items.py` (112): paint SIGNATURE: `painter.drawImage(self.box, image)` with smooth transform; the image
  comes from `ImageStore` (decoded `QImage` per id, kept by `OverlayInteraction`, scaled copy cached when the screen
  size is below half the pixel size, to avoid aliasing). If the new code pushes the file over 280 lines, move
  painting of marks/signatures to `ui/overlay_paint.py`.
- `ui/overlay_geometry.py` (60): `resize` limits per kind: SIGNATURE width 12..600 pt, aspect ratio kept (the
  existing diagonal projection already keeps it; do not add free corner resize).
- `ui/save_actions.py` (114): both `bake(...)` calls pass `images=window.pages.overlay.model.images`.
- `ui/editing.py` (66): creates `Library()`, `SignatureMenu`, `SignatureTool`; `retranslate` forwards.
- `strings/ru.py`, `strings/en.py`: new groups `sig.*`, `person.*`, `library.*`, `typed.*`, `scan.*`, `tool.signature`;
  equal key and placeholder sets (existing test).
- `THIRD_PARTY.md`: the developer replaces the "scheduled for task 4" paragraph by the font rows (the architect may
  only edit `docs/`). `docs/architecture.md` (§1 fonts "task 3", §2 row 3 module list, §5 library row "task 3") is
  already updated in this design round.
- `main_window.py` (284 lines): no change expected. If one is needed, move code out first.

## Interfaces

### Library data (`library/model.py`, `library/store.py`)
Location: `paths.library_dir()` (= `data_dir()`), files `library.json` and `signatures/<id>.png`. Nobody builds these
paths except `Library`.

```python
SIGNATURE, INITIALS = "signature", "initials"
HOTKEYS = ("1","2","3","4","5","6","7","8","9","0")
MIN_WIDTH, MAX_SIDE, MAX_BYTES = 600, 4000, 8_000_000
@dataclass(frozen=True)
class Person:  id: str; name: str | None; role: str | None   # role "me" | "wife" | None; name None = show tr("person."+role)
@dataclass(frozen=True)
class LibraryItem: id: str; person: str; kind: str; label: str; width: int; height: int
                   source: str   # "typed" | "scan"
                   hotkey: str | None; created: str   # ISO 8601 UTC, informational
class LibraryError(Exception): key: str      # tr() key: "library.bad_image" | "library.save_failed" | "library.missing_image" | "library.last_person" | "library.not_found"

class Library(QObject):
    changed = Signal()
    def __init__(self, root: Path | None = None)       # root None -> library_dir() at call time; never raises
    def people(self) -> list[Person]; def items(self, person_id: str | None = None) -> list[LibraryItem]
    def get(self, item_id: str) -> LibraryItem          # LibraryError("library.not_found")
    def person_name(self, person: Person) -> str        # name or tr("person." + role)
    def add_person(self, name: str) -> Person
    def rename_person(self, person_id: str, name: str) -> None
    def delete_person(self, person_id: str) -> list[str]  # removes the person's items; returns deleted item ids; last person -> LibraryError("library.last_person")
    def move_person(self, person_id: str, delta: int) -> None     # delta +-1, clamped
    def add_item(self, person_id: str, kind: str, png: bytes, *, label: str, source: str) -> LibraryItem
    def rename_item(self, item_id: str, label: str) -> None
    def move_item(self, item_id: str, delta: int) -> None           # order inside (person, kind) groups, clamped
    def assign_person(self, item_id: str, person_id: str) -> None   # moves an item to another person (appended last)
    def set_hotkey(self, item_id: str, key: str | None) -> None     # key in HOTKEYS or None; steals from the previous owner
    def delete_item(self, item_id: str) -> bool                      # False when already gone
    def by_hotkey(self, key: str) -> LibraryItem | None
    def png_bytes(self, item_id: str) -> bytes                       # LibraryError("library.missing_image") if unreadable
```
`library.json` (version 1, unknown top-level keys preserved on save, arrays are the order):
```json
{"version": 1,
 "people": [{"id": "p_me", "name": null, "role": "me"}, {"id": "p_wife", "name": null, "role": "wife"}],
 "items": [{"id": "s_3fa9c2d41b7e0a55", "person": "p_me", "kind": "signature", "label": "Alex Eygenson",
            "width": 1200, "height": 380, "source": "typed", "hotkey": "1", "created": "2026-11-28T10:00:00Z"}]}
```
- Ids: persons `p_<8 hex>` (defaults `p_me`, `p_wife`), items `s_<16 hex>` from `secrets.token_hex`. The PNG path is
  always `signatures/<id>.png`; the file name is never stored and never built from user text (no path traversal).
  Loader accepts ids only matching `^[a-z]_[0-9a-f_a-z]{1,40}$`.
- Strings: label and person name are stripped, control characters removed, 1..60 chars (empty label falls back to a
  `tr` default like "Signature 3"); person names unique is NOT required.
- Default hotkeys on `add_item`: if the person has `role` me/wife, the item is that person's first of its kind, the
  default key (me: signature `1`, initials `2`; wife: `3`, `4`) is free, set it. Never reassign on later changes.
- Defaults at first run: the two default persons exist in memory; nothing is written until the first mutation
  (starting the app creates no files and no directory).
- PNG check in `add_item` (`imaging.png_info`): decodes with `QImage.fromData`, has alpha, `MIN_WIDTH <= width <=
  MAX_SIDE`, `height <= MAX_SIDE`, `len <= MAX_BYTES`, at least one pixel with alpha > 0. Else
  `LibraryError("library.bad_image")`, nothing written. PNG is stored exactly as given (no metadata added).
- Write order (crash safety): `add_item`: write PNG (`atomic_write_bytes(..., mode=0o600)`), then `library.json`; if
  the JSON write fails, delete the new PNG, roll back memory, raise `library.save_failed`. `delete_item/person`: write
  JSON first, then unlink the PNG(s) (a crash leaves an unreferenced PNG, harmless; unlink failure only logs a
  warning). Deleting twice: second call returns False. Rename/move/hotkey: JSON only.
- Permissions on POSIX: library dir and `signatures/` `0700` (via `ensure_private_dir`, also tightened at load),
  `library.json` and PNG files `0600`. Windows: skipped silently.
- Logging: never log image bytes, labels, person names, or full library paths; log only counts and error types.

Load tolerance (never raises, never deletes or overwrites a PNG):
| Case | Result |
|---|---|
| No file / empty file | defaults, no write |
| Invalid JSON, wrong top-level type, wrong `version` type | rename to `library.json.bad` (replaces an older `.bad`), warn; then **adopt orphans**: every `signatures/*.png` whose stem is a valid id and that passes `png_info` becomes an item of the first person, kind `signature`, label `tr("library.recovered", n=...)`, source `scan`; written to a new `library.json` |
| Valid JSON, one bad person/item entry (wrong types, bad id, unknown kind, duplicate id) | that entry is dropped, the others are kept, JSON is not renamed; a count is logged |
| Item whose PNG is missing | entry dropped from memory (file cannot be missing, nothing to delete), logged by count; the JSON is rewritten only on the next mutation |
| Item with a corrupt PNG | entry kept; `png_bytes` raises `library.missing_image`; thumbnails show a placeholder; placing is refused with that message |
| Item with a person id that does not exist | moved to the first person |
| Zero valid people | the two defaults are added |
| Hotkey duplicates or not in `HOTKEYS` | first owner keeps it, others get `None` |
| `library.json` unreadable (permission) | defaults in memory, **no write** that session (so nothing is overwritten); warn |
| `signatures/` or root is not a directory | `library.save_failed` on mutation; app keeps running |
A file `library.json` larger than 2 MB is treated as invalid. Orphan adoption looks at most at 500 files.

### Typed signatures (`library/hand_fonts.py`, `library/render_typed.py`)
```python
@dataclass(frozen=True)
class HandFont: key: str; family: str; path: Path; cyrillic: bool   # cyrillic computed from the file
FONTS: tuple[HandFont, ...]           # built once at import from the bundled files, in display order
CYRILLIC = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя"  # 66 letters
def needed_chars(text: str) -> set[str]           # every character except whitespace; NFC first
def fonts_for(text: str) -> list[HandFont]        # fonts where pymupdf.Font(fontfile).has_glyph(ord(c), fallback=False) is true for every needed char; empty text -> all fonts
def clean_typed(text: str) -> str                 # NFC, newlines/tabs to a space, control chars removed, strip, max 40 chars
def render_typed(text: str, font: HandFont, color: str, *, width: int = 1200) -> bytes | None   # PNG; None if text empty or a glyph is missing
```
- `cyrillic` is true only if the font has all 66 letters above (checked from the file with `has_glyph`, never typed in).
- `render_typed`: `pymupdf.open()`, one page big enough for the text plus a margin of 0.6 em on every side (overhang of
  flourish fonts), `TextWriter.append` with `pymupdf.Font(fontfile=...)`, black text, `page.get_pixmap(alpha=True,
  matrix=...)` scaled so the **ink** width is `width` px (two passes: measure at a small scale, then render; cap the
  page pixmap at 8 MP). Take only the alpha plane, crop to the ink box with a 4 px margin (`alpha_bbox`, threshold
  alpha > 8), cap the width at `MAX_SIDE`, then `make_png(alpha, w, h, COLORS[color])`. Output width >= 600 always
  (the default 1200 gives room; if the cropped ink is narrower than 600 because of a degenerate string such as ".",
  scale the pixmap up instead of failing, bounded by the 8 MP cap, else `None`).
- A string of only punctuation is allowed. A missing glyph never reaches the renderer: callers use `fonts_for`.
- The preview in the dialog calls the same function with `width=420`.

Fonts to bundle (names from the Google Fonts repository, `ofl/<dir>/`; developer confirms the exact file names):
| Family | Folder | Expected file | Expected script |
|---|---|---|---|
| Marck Script | `marckscript` | `MarckScript-Regular.ttf` | Latin + Cyrillic |
| Bad Script | `badscript` | `BadScript-Regular.ttf` | Latin + Cyrillic |
| Caveat | `caveat` | `Caveat[wght].ttf` (variable, default instance is used) | Latin + Cyrillic |
| Great Vibes | `greatvibes` | `GreatVibes-Regular.ttf` | design says Cyrillic: verify |
| Dancing Script | `dancingscript` | `DancingScript[wght].ttf` | Latin (verify) |
| Allura | `allura` | `Allura-Regular.ttf` | Latin |
| Alex Brush | `alexbrush` | `AlexBrush-Regular.ttf` | Latin |
| Sacramento | `sacramento` | `Sacramento-Regular.ttf` | Latin |
Reserve (only if fewer than 4 of the eight pass the 66-letter check; add in this order until 4 pass; total stays <= 10):
`kaushanscript/KaushanScript-Regular.ttf`, `pacifico/Pacifico-Regular.ttf`, `neucha/Neucha-Regular.ttf`,
`comforter/Comforter-Regular.ttf`. The result (which fonts really cover Cyrillic) goes into `notes.md` and
`THIRD_PARTY.md`. **If the files cannot be downloaded from the official repository (`github.com/google/fonts`,
raw files) in the developer's environment: stop with `needs_human` and list exactly the files above that are
missing; do not take fonts from other sites, system folders or pip packages.**

### From an image (`library/scan_source.py`, `library/from_scan.py`)
```python
def load_sheet(path: Path, page: int = 0) -> QImage            # raises ScanError(key)
def pdf_page_count(path: Path) -> int
class ScanError(Exception): key: str   # "scan.bad_image" | "scan.too_large" | "scan.pdf_protected" | "scan.unreadable"
class Cutout:
    def __init__(self, sheet: QImage, rect: QRectF, angle: float, *, max_width: int | None = 900)
    def auto_cut(self) -> int                                   # automatic cutoff on the ink-strength scale 0..255
    def alpha(self, sensitivity: int = 0) -> tuple[bytes, int, int]   # alpha plane, w, h; sensitivity -50..+50 shifts the cutoff
    def ink_color(self, alpha: bytes) -> tuple[int, int, int]   # dominant pen colour of the strongest ink pixels
def cut_png(sheet: QImage, rect: QRectF, angle: float, sensitivity: int, ink: str) -> bytes | None
                                                                # ink "keep" | "black" | "blue"; full resolution; None if no ink found
```
- `load_sheet`: PNG/JPG/TIFF by `QImageReader` with `setAutoTransform(True)` (EXIF orientation), reject before decoding
  when width*height > 80 MP (`scan.too_large`); PDF through PyMuPDF `get_pixmap` at 200 dpi, long edge capped at 5000
  px (page index checked); password-protected PDF -> `scan.pdf_protected` (no password prompt in this task). The
  decoded sheet is returned as RGB32 without alpha (alpha flattened over white). The path is never logged.
- `rect` is in sheet pixels, `angle` in degrees (-15.0..+15.0, positive = the sheet content is rotated clockwise
  and is turned back counter-clockwise; the UI slider labels it "straighten"). Out of range values are clamped.
- Cutout steps (recommended method; the **tests below are the contract**, any C-speed method meeting them is fine, and
  no per-pixel Python loops over the whole crop in the preview path):
  1. Take the rect expanded so that after rotating by `-angle` about its centre nothing outside the selection is
     needed, render it through `QPainter` (smooth transform) into a white-filled RGB image; limit width to
     `max_width` for preview (`None` = full resolution, capped at 3000 px).
  2. Grey image; paper estimate = grey downscaled to about 1/8, grey closing (max then min filter, 3x3, on the small
     array), upscaled smooth; the closing removes strokes thinner than about 12 px at that scale so ink does not
     enter the paper estimate and a shadow gradient does.
  3. `strength = clamp(paper - grey)` per pixel (for example `QPainter.CompositionMode_Difference` of the grey image
     over the paper image, or any equivalent). Strength 0 = paper, high = ink.
  4. Cutoff: robust automatic value, for example `max(12, 0.45 * mean strength of the strongest 1% pixels)`; `sensitivity`
     shifts it by +-50 steps in the range 4..250 (higher sensitivity = lower cutoff = more ink kept). Alpha via a
     256-entry table with a soft ramp (alpha 0 at `cutoff*0.5`, 255 at `cutoff*1.5`, linear) applied with
     `bytes.translate`. Remove isolated specks: connected groups smaller than 0.02% of the crop area are cleared
     (optional, only if tests need it).
  5. Ink colour: `keep` = mean RGB of source pixels with alpha >= 230 (sample every 4th pixel); `black`/`blue` from
     `COLORS`. Crop to `alpha_bbox` (threshold alpha > 8) with a 4 px margin. If width < 600 scale the alpha plane up
     (smooth) to 600 wide; if the source resolution was poor (scale factor > 1.5) the dialog shows `scan.low_res`;
     if width > 3000 scale down. `make_png(...)`.
- If no ink is found (empty alpha after crop) `cut_png` returns `None` and the dialog shows `scan.no_ink`.

### PNG helper (`library/imaging.py`)
`make_png(alpha: bytes, w: int, h: int, rgb: tuple[int, int, int]) -> bytes`: builds straight (non-premultiplied)
RGBA with the constant colour in every pixel (also at alpha 0) via a `QImage(..., Format_RGBA8888)` and `QImage.save`
to PNG in a `QBuffer`; no text chunks. Never uses premultiplied formats for saving.
`alpha_bbox(alpha, w, h, threshold=8) -> (x0, y0, x1, y1) | None`, `crop_alpha`, `rescale_alpha`, `png_info(png) ->
(w, h, has_alpha, ink_pixels > 0)`. All work on `bytes`/`memoryview` slices (for example `row.strip(b"\0")`,
`data[3::4]`), not on per-pixel Python loops.

### Overlay item and bake (`core/overlay.py`, `core/bake.py`, `core/bake_image.py`)
`OverlayItem(kind=SIGNATURE, image=<library item id>, rect=<canonical>, turn=<page rotation at creation>)`; `text=""`,
`size`/`color` unused (defaults). Z-order: after whiteouts, in creation order with the other kinds (unchanged rule).
Display rect and rotation are exactly as other kinds (`item.frame(geometry)`); no new conversion exists.
```python
def insert_signature(page: pymupdf.Page, item: OverlayItem, png: bytes, known: dict[str, int]) -> None
```
- Called with `page.set_rotation(0)` already applied (like whiteout). Calls `page.insert_image(pymupdf.Rect(item.rect),
  stream=png, keep_proportion=False, overlay=True, rotate=<angle so the image is upright in the item frame>)`. The
  rect already has the shape of the unrotated frame (width/height swapped for `turn` 90/270), the aspect ratio is kept
  by the item geometry. The correct `rotate` value for each `turn` (0/90/180/270) is **found with the corner-colour
  test below**, not guessed; the contract is the observable result.
- Reuse: the first insertion of an image id stores the returned xref in `known` (created once per `bake` call);
  later insertions of the same id on any page pass `xref=` so the file holds one image object per library item.
- The PNG bytes are inserted unchanged (no downscale, no JPEG recompression, no flattening); PyMuPDF writes the
  colour data lossless with an `/SMask` from the alpha channel.
- Missing PNG for an item (`images` lacks the id) or `insert_image` returns 0/raises -> `SaveError("save.failed")`.
- Whiteout interplay: a signature never counts as covered image (it is inserted after redaction and after the
  fingerprints are taken); the existing audit and the raster fallback run unchanged. A signature on a whiteout page
  stays visible and sharp also when that page falls back to rasterising.

### Placing (`ui/signature_tool.py`, `ui/signature_menu.py`)
- `SignatureMenu`: a `QToolButton` (text "Signature", `InstantPopup`) inserted at `tool_slot`, after the colour combo.
  Menu content: for each person (in order) a section header (`menu.addSection(name)`), then that person's signatures,
  then initials, each as a `QWidgetAction` whose widget paints `paint_tile` (thumbnail 40 px logical height, device
  pixel ratio aware) plus the label and, if set, the hotkey in grey; click triggers `Tools.arm_signature(id)` and closes
  the menu. A person without items shows a disabled "(empty)" line. Last entries: separator, "Manage signatures...".
  The button is disabled when no document is open; Manage stays reachable through the Edit menu entry
  "Manage signatures..." that is always enabled.
- `Tools.arm_signature(image_id)`: only with an open document; finishes the text editor first (like `activate`),
  unchecks the tool group, sets `kind = Kind.SIGNATURE`, `signature_id`; status message `sig.click_to_place` with the
  label; the viewport cursor becomes a cross. Esc, choosing another tool, or placing resets (single-shot like all
  tools). If `library.png_bytes(id)` fails: message `library.missing_image`, nothing armed.
- `SignatureTool.place(page, point)` (called from `OverlayInteraction.press`): reads the PNG (`Library.png_bytes`),
  `model.register_image(id, png)` if not present, computes the box in the **display frame of the page**, builds the
  `OverlayItem` with `turn = geometry.rotation`, `rect` via `in_frame`, pushes `AddItem`, selects it.
  Default size: points per pixel `k = min(W0 / w_px, H0 / h_px)` with `(W0, H0) = (150, 70)` pt for signatures and
  `(60, 40)` pt for initials; if the result is wider or taller than 90% of the page, scale it down to fit; centred on
  the click, clamped inside the page (`bounded`). Never fails because of the click being near an edge.
- Hotkeys: `SignatureTool.hotkey(event)`; handled in the page view's key path (like Delete, not a window shortcut, so
  the search field and the text editor never lose digits). Conditions: no text editor open, no modifiers (Shift, Ctrl,
  Alt, Meta absent), `event.text()` in `HOTKEYS`, a document is open, `library.by_hotkey(key)` exists. It then calls
  `arm_signature` exactly like the menu. The user must have the page view focused (it is after clicking a page or
  closing a menu; documented in the dialog hint).
- Manage: Edit menu item "Manage signatures..." (no shortcut) and the last menu entry open `LibraryDialog`
  (modal, parent = window). The dialog works with `Library` directly; the open document and its placed items are not
  affected by edits (see decision 5).

### Dialogs
- **Typed** (`typed_dialog.py`): name field (`maxLength` 40, `clean_typed` applied), kind radio (Signature / Initials),
  person combo (preselected from Manage), colour combo (Dark blue default, Black), font list below. The list shows
  `fonts_for(text)` only; each row = preview PNG of the text in that font and colour on a white tile plus the family
  name. A debounce timer (150 ms) re-renders after typing, cache keyed `(text, font, colour, width)`; rows paint with a
  delegate from a `QPixmap` role (task 2 lesson: no `QIcon`/IconMode for this). Empty text: rows show the family name
  and "Aa"-style sample from `tr("typed.sample")`. No font covers the text: list empty, label `typed.no_font`, OK
  disabled. OK renders at 1200 px, `Library.add_item(source="typed", label=text)`; `LibraryError` -> message box,
  dialog stays open.
- **From image** (`scan_dialog.py`): "Open image..." (non-native `QFileDialog`; filter images `*.png *.jpg *.jpeg *.tif
  *.tiff` and `*.pdf`); PDF with more than one page shows a page spin box. `ScanView` inside a `QScrollArea` shows the
  sheet with zoom (buttons and Ctrl+wheel, 10%..400%, fit on load); a drag draws the selection rectangle (dragging
  again replaces it; "Reset selection"); the rectangle is stored in sheet pixels. Controls: straighten slider
  -15.0..+15.0 degrees (step 0.5) with a spin box, background-removal slider -50..+50 plus "Auto" button (resets to 0),
  ink radio (Keep colour / Black / Dark blue), kind radio, person combo, name field (default `tr("scan.default_label")`
  with a counter). Two previews side by side at the same scale: checkerboard and white (`scan_preview.py`), updated
  within 200 ms of a control change on a 900 px working crop (`Cutout` is rebuilt only when the rectangle or the angle
  changes; sensitivity and ink only redo the table lookup). "Add to library" runs `cut_png` at full resolution, adds
  the item and **keeps the dialog and the selection** for the next item (counter "Added: n"); "Close" ends. The hint
  line states the one-colour-per-item limit.
- **Manage** (`library_dialog.py`, `library_people.py`): left list of people with buttons Add, Rename, Delete (with a
  confirmation naming the number of items), Up, Down; right list of that person's items with thumbnails (custom
  delegate), label and hotkey; buttons Type..., From image..., Rename, Delete (confirmation), Up, Down, "Move to
  person" combo, and a hotkey combo (`-`, `1`..`0`) that calls `set_hotkey`. Refreshes on `library.changed`. Strings via `tr`;
  `retranslate()` like the other dialogs.

## Behaviour on failure
- Library files: see the load-tolerance table and write order above. A failed mutation leaves memory and disk as they
  were (add) or at worst an unreferenced PNG (delete); the user sees `library.save_failed`; the app keeps running.
- Bad scan input: not an image, too large, unreadable PDF, protected PDF, empty selection, selection smaller than 20 x
  20 px, no ink: translated message, nothing added, dialog stays open. A selection that touches the sheet edge or
  extends outside it is allowed (outside = paper).
- Placing: library image unreadable -> message, nothing armed. Page too small for the item -> scaled down; a page
  whose size cannot hold even the minimum width (12 pt) -> `item.no_room`.
- Save: missing image bytes or PyMuPDF error -> `SaveError("save.failed")`, target untouched (existing guarantees).
  Saving twice gives the same content. A document with signatures saved over an encrypted original behaves as before.
- Undo/redo of placement and deletion works from the in-memory image pool, independent of the library.
- Fonts missing from the install (broken package): `FONTS` skips a missing file with a warning; if none remain the
  Typed dialog shows `typed.no_font`; the app still starts.
- Nothing is written outside `data_dir()`; no temporary copy of a scan or of a signature is made; no network.

## Tests
Run `QT_QPA_PLATFORM=offscreen python -m pytest -q`; report real command and counts. Files stay under 300 lines;
split tests by topic. Generated data only, no binary fixtures in git. `HOME` and `XDG_DATA_HOME` monkeypatched to
`tmp_path` in every test that touches the library.

1. **Fonts** (`tests/test_hand_fonts.py`): 8..10 fonts; every file and its `OFL.txt` exist in the installed package
   tree; each family has a row in `THIRD_PARTY.md`; `>= 4` fonts have `cyrillic` true and `cyrillic` equals the
   66-letter `has_glyph` check recomputed in the test; `fonts_for("Alex")` = all, `fonts_for("Алекс")` = exactly the
   Cyrillic ones, `fonts_for("Alex Алекс")` the Cyrillic ones, `fonts_for("日本")` = empty, `fonts_for("")` = all, spaces
   and punctuation never exclude a font that has the letters (`A.E.`, `А.Э.`, `Ёлкина-Щукина`).
2. **Typed render** (`tests/test_render_typed.py`): for each font x each string it lists (Latin: `Alex Eygenson`,
   `A.E.`; Cyrillic: `Алекс Эйгенсон`, `А.Э.`, `Ёлкина-Щукина`): PNG decodes, has alpha, width >= 600 and <= 4000,
   ink exists, tight crop (ink touches all four sides within 6 px), corner pixels alpha 0, **no missing-glyph box**: each
   non-space character rendered alone produces non-empty ink that differs from the rendering of a code point the
   font does not map (for example U+E000 through the same function with the glyph check bypassed in the test); colour:
   every pixel with alpha > 0 has RGB equal to the requested colour (+-0 since constant), proves no premultiply bug;
   `render_typed` returns `None` for empty text and for a text with a missing glyph; preview width 420 works; `black`
   and `blue` differ as expected; run time for all combinations is bounded (< 60 s total).
3. **Library** (`tests/test_library_store.py`, `tests/test_library_files.py`): first run has two default persons and
   writes nothing; create person/item, rename, delete, reorder (items and persons), move to another person, hotkeys
   (defaults 1-4 by role and kind, steal, invalid key rejected, key kept when other things change); restart (new
   `Library` on the same dir) gives equal state; POSIX modes (dir 0700, `signatures` 0700, json and PNG 0600, also after
   a rewrite; also when the directory pre-exists with 0755, skipped on Windows); atomic write: monkeypatch
   `os.replace` to raise on the JSON write -> `library.save_failed`, new PNG removed, previous JSON bytes unchanged, a
   retry succeeds; delete order (json first); every load-tolerance row in the table with real files: invalid JSON
   renames to `.bad`, adopts valid orphan PNGs, never deletes a PNG; one bad entry among good ones; path traversal ids
   (`../x`, absolute, `s_..%2f`) are dropped; oversized/blank/narrow/non-PNG bytes rejected by `add_item`; corrupt PNG
   keeps the entry and `png_bytes` raises; no PNG bytes, labels or full paths in `caplog`.
4. **From image** (`tests/test_from_scan.py`, generator in `tests/scan_factory.py`): the "scanned sheet" is generated with
   `QPainter`: paper `(232, 228, 214)` with mild noise, a diagonal shadow gradient darkening one corner by about 30 %,
   4 ink groups (two blue `(30, 50, 160)`, two black, thick and thin curved strokes, 3-8 px wide, drawn on a separate mask
   layer too), whole sheet rotated by +4 degrees, a grey `(150,150,150)` background border around the paper in one variant
   (the "photo"). Assertions with the known mask (`truth`): after `Cutout(rect around group 1, angle -4)`: alpha 0 for
   >= 99.5 % of pixels farther than 3 px from truth; alpha >= 128 on >= 95 % of core stroke pixels; no connected
   background patch (shadow, paper edge, grey border) with alpha > 0 larger than 0.1 % of the crop; crop tight (ink
   touches all four sides within 6 px) and `width >= 600`; straightening: an almost horizontal long stroke has an ink
   bounding box height <= 1.3 x its stroke width + 4 px after angle correction and clearly larger (> 2x) without it;
   `sensitivity` monotonic (ink pixel count non-decreasing from -50 to +50) and +-50 both still give valid PNGs;
   ink `keep` on the blue group returns RGB within 25 per channel of `(30,50,160)`, on the black group within 25 of
   the stroke colour; `black` / `blue` return exactly `COLORS` values; constant RGB at alpha 0 pixels; four cut-outs from
   the same sheet all succeed and are independent (calling twice gives identical bytes); empty region -> `None`;
   selection outside the sheet or partly outside works; the 900 px preview and the full-resolution output give the same
   ink bounding box aspect within 5 %; preview recompute after changing only `sensitivity` < 1 s on a 900 x 400 crop.
   `load_sheet`: PNG, JPEG, TIFF written by Qt, a 2-page PDF (page 1 and 2), JPEG with EXIF orientation 6, a text file
   named `.png`, an 81 MP header, a password PDF -> the listed `ScanError` keys.
5. **Overlay, bake, save** (`tests/test_signature_bake.py`; PNGs produced by `render_typed` and `cut_png`, so the whole
   chain is covered): place "my signature" and "wife's initials" on an unrotated page, a 90-degree page, a 270-degree
   page and an offset-cropbox page (and 180); save (`bake` + `save_pdf`), re-open with PyMuPDF:
   - `page.get_image_info()` gives the image bbox in displayed coordinates within 2 pt of the rect computed from the
     model with `PageGeometry.rect_to_display`; each item present once; one image object per library item even if
     placed on three pages (`doc.get_page_images`/xref equality);
   - the image has a soft mask (`get_images(full=True)` smask xref != 0) and `extract_image` of the base image has
     the same pixel width and height as the stored PNG (not smaller) and the RGB equals the ink colour;
   - **no white box**: render the saved page and the same page saved without the signature at 2x zoom; inside the item
     rect, pixels more than 3 px away from ink (mask from the PNG alpha scaled to the item rect) equal the unsigned
     render within 2 levels per channel; pixels on strong ink are close to the ink colour;
   - **orientation**: a test PNG with four different corner colours and a non-square shape placed on turn 0, 90, 180,
     270 renders with the same corner colours at the same *displayed* corners (this test decides the `rotate` values);
   - sharpness: rendering the page at 4x and comparing the item area to the PNG scaled to the same size with
     `QImage` bilinear gives mean absolute difference below a bound chosen from the measured value in the developer's
     run (recorded in notes), and the embedded image is never downsampled;
   - whiteout + signature in one save (item added before and after the whiteout; with the raster fallback pages too):
     the signature stays visible, the covered word is gone, no `SaveError`;
   - rotating the page after placing (`RotatePages`) keeps the signature on the same content spot; deleting a page drops
     its signatures; deleting the library item after placing still bakes (decision 5);
   - missing image id -> `SaveError("save.failed")`, target untouched; output size of 3 pages x 2 items bounded (< 600 KB);
   - original bytes unchanged for Save as; overwrite Save works; the file re-opens in PyMuPDF without warnings.
6. **UI** (`tests/test_signature_ui.py`, pytest-qt, offscreen, patched library dir): toolbar has the five old tool
   buttons plus the Signature menu button and no "signature" tool action in the group; menu shows persons as sections
   with thumbnails (grab the menu: the thumbnail tile area has non-background pixels, light and dark theme), "(empty)" line,
   "Manage signatures..."; choosing an item then a real mouse click on page 1 at zoom 100 % and 250 % and on the rotated page
   creates a SIGNATURE item whose canonical rect, `turn`, scene rect and default size follow the rules above; edge
   clicks stay inside the page; tool is single-shot; Esc cancels; hotkeys 1-4 arm the right items, are ignored with
   Ctrl/Shift/Alt, while the text editor is open, with no document, and when unassigned; digits typed in the search
   field do nothing; move, corner resize keeps aspect ratio (within 0.1 %) and clamps at 12 / 600 pt and at the page
   edge, Delete, undo, redo (model equality at each step); undo/redo works after the library item was deleted; save
   from the window then re-open shows the image; Typed dialog: list changes with the text (Latin: all, Cyrillic: only
   Cyrillic fonts), no font -> OK disabled, rows are painted (pixel probe), OK adds an item of the chosen kind/person;
   Scan dialog (patched file chooser, generated sheet on disk): set selection programmatically and with a real mouse
   drag, angle and sensitivity change both previews (pixel probe: checkerboard preview shows both tile colours, white
   preview has ink), add three items in a row, dialog stays open, library has three items; Manage dialog: add, rename,
   reorder, delete with confirmation, hotkey combo, person add/rename/delete, language switch updates texts.
   i18n: key sets and placeholders equal, every `tr("..")` key exists, source scan finds no `print(` and no
   `urllib`/`QtNetwork`, file size test passes, `grep`-style test that no module in `pdf_signer/` other than `paths.py`
   builds `library.json`/`signatures` paths.
7. **User check (live, KDE/Wayland)** — only the user can do it. Create "Alex Eygenson" and "Алекс Эйгенсон" typed
   signatures (try several fonts, both colours) and `A.E.`/`А.Э.` initials; scan a sheet signed with a real pen, open
   the scan in "From image", cut four items (two signatures, two initials, one of them with a deliberately
   skewed sheet), compare preview on checkerboard and white, adjust the slider on a shadowed photo; give the wife's
   items to "Жена"; restart the app and check they are still there; set a hotkey; sign the CV and a PDF form
   with the menu and with hotkeys 1-4, move and resize, undo, save as `..._signed.pdf`, open it in Okular and
   Firefox, zoom in and print preview: no white box around the ink, sharp edges, right position; repeat on a page
   rotated by 90 degrees.

## Risks
- **Ink separation quality on real photos** is the main product risk. Tests use a synthetic sheet; real scans differ.
  Mitigation: auto cutoff plus slider, preview on both backgrounds, and the live check with the user's real scan. If it
  disappoints, the fix stays inside `Cutout` (same interface).
- **`insert_image` rotation on rotated pages** (like task 2's insert space): decided by the corner-colour test.
- **MuPDF `TextWriter` with variable fonts** (Caveat, Dancing Script): default instance only. If a variable font fails
  to render or its glyph test differs, replace it by a static Google Fonts file of the same family or by a reserve family
  and record it in `notes.md`.
- **Great Vibes / Dancing Script Cyrillic**: design assumes Great Vibes has Cyrillic; the file decides.
- **Performance without numpy**: all pixel work must stay in C-speed byte operations; the timing test guards the
  preview path. Background estimation on the 1/8 grid is a small pure-Python loop (about 15 k cells).
- **QWidgetAction in a menu** has weaker keyboard navigation than plain actions; hotkeys and the Manage dialog are the
  keyboard path. Developer verifies painting with the pixel probe (task 2 had a paint bug with QIcon/IconMode).
- **Privacy**: the library holds images of signatures (design 5). Permissions are the only protection; nothing is
  logged; scan sheets are never copied; `library.json.bad` keeps old data (also private, 0600 after rename because the
  original mode is preserved by `replace`).
- **Two app instances** write the library last-writer-wins; accepted, out of scope.
- File size: `overlay_interaction.py` (265), `main_window.py` (284), `page_view.py` (236) must not grow past 300;
  hooks are one or two lines, logic is in the new modules.

## Ask first
The developer stops with `needs_human` before: adding any runtime dependency (numpy, Pillow, fontTools, opencv,
scipy); adding or changing keys in `settings.json`; changing the `library.json` layout above; fetching fonts from
anywhere other than the official Google Fonts repository (and stops if that fails, listing the missing files);
bundling a font whose licence is not SIL OFL; changing `PageGeometry`, the canonical convention, the bake/whiteout
audit, the save pipeline or the undo model beyond the listed hooks; adding toolbar buttons beyond the Signature menu;
raising the 300-line limit; touching install scripts or packaging; starting worker threads; storing or copying a scan
sheet anywhere; any network access.

## Steps
Each step builds, passes its tests and the previous tests, and can be checked alone.
1. **Fonts**: download the families from the official repository with their `OFL.txt`, `library/hand_fonts.py`
   (`FONTS`, coverage from files, `fonts_for`, `clean_typed`), `THIRD_PARTY.md` rows, tests §1. Report the real Cyrillic
   coverage per font in notes.md. Stop with `needs_human` if the download fails.
2. **Imaging and typed render**: `library/imaging.py`, `library/render_typed.py`, tests §2.
3. **Library store**: `core/fsutil.ensure_private_dir`, `library/model.py`, `library/store.py`, tests §3 (all failure rows).
4. **From image core**: `library/scan_source.py`, `library/from_scan.py`, `tests/scan_factory.py`, tests §4. Record the
   measured numbers (recall, precision, timing) in notes.md.
5. **Signature as overlay item and bake**: `Kind.SIGNATURE`, `OverlayItem.image`, `OverlayModel.images`, `core/bake_image.py`,
   `bake(images=...)`, `save_actions` pass-through, resize limits, painting in `overlay_items`, tests §5 and the old
   overlay tests still green. Record the proven `rotate` mapping.
6. **Placing UI**: `Tools` loop fix, `arm_signature`, `signature_paint`, `signature_menu`, `signature_tool`, hotkeys,
   Edit menu entry "Manage signatures..." (in this step it opens a minimal read-only `LibraryDialog` that lists the
   items; step 7 completes it), strings, UI tests of §6 for menu, placing, hotkeys, undo. Items for the tests are
   added through `Library.add_item` with PNGs from `render_typed`.
7. **Typed dialog and Manage dialog**: `typed_dialog.py`, `library_dialog.py`, `library_people.py`, strings, tests §6
   (typed + manage parts). After this step the user can create typed signatures and sign a PDF.
8. **Scan dialog**: `scan_dialog.py`, `scan_view.py`, `scan_preview.py`, strings, tests §6 (scan part).
9. **Finish**: full test run with counts, file-size and strings checks, update `notes.md` with commands, measured values,
   the font coverage table, deviations, and the user's live-check list (§7).
