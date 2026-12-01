# Task 019: export PDF to Word, Excel and open formats (plan item 14)

User decisions (2026-12-01): python-docx + openpyxl (exact pins) and our own ODF writer; whiteout
content left out; items added in the app (typed text, dates, signatures, initials, marks) ARE
exported as on screen; all xlsx/ods cells are text. Orchestrator: a test-only hook for one
export in the frozen app is allowed; the uninterruptible MuPDF call is a documented residual risk.
Round 2 (orchestrator): NO second thread or process for PyMuPDF. Every PyMuPDF call (bake, open,
extraction, mark rendering) runs on the GUI thread, one page per `QTimer` step like
`ui/render_queue.py`; only pure-Python writing and `atomic_write_bytes` run on a worker. Linux has
no installer by design (`install.sh`); Package covers windows and macos-arm only.

## Goal

«Файл → Экспорт…» (File → Export…) saves the open text PDF as `.docx`, `.xlsx`, `.odt` or `.ods`,
as on screen. Word/Writer files get text, images and simple tables; Excel/Calc files get the
tables, one cell per table cell. A scan gets a clear message (use OCRmyPDF first). The source
PDF is never changed. The dialog says the layout is approximate and whiteout is not redaction.

## Out of scope

OCR; layout fidelity (columns, floating text, fonts beyond bold/italic/size); headers, footers,
lists, hyperlinks, forms, annotations; number/date detection; a new setting; any change to save,
bake or convert; redaction (whiteout stays a visual cover, same guarantees as Save).

## Decisions

1. **Source = the baked snapshot Save would write.** On the GUI thread, like `save_actions.write`:
   `bake(document, items, images=model.images)` with `items` = all overlay items except the
   marks (point 2). The bytes hold order, deletions, rotation, typed text, dates, signatures and
   whiteout removal. Nothing is saved or reloaded. The exporter has no whiteout rule: `bake`
   really removes covered content (even partly covered words). The stepper opens the snapshot
   with `pymupdf.open(stream=data)` (decision 4), closes it at the end, on error and on cancel.
   `bake` time is unbounded, as in Save. `SaveError(key)` → shown with that key;
   `WhiteoutFallback` → `export.whiteout_fallback`, nothing written.
2. **Added items.** Typed text and dates are real text in the snapshot (`insert_text`), exported
   as paragraphs (a test proves it survives `subset_fonts`). Signatures and initials are images
   in the snapshot (alpha kept, Extraction 3). Marks are vector paths, not found by
   `get_image_info`: per mark `MarkSpec(page_index, kind, color, box)` is taken on the GUI thread
   (`box = item.frame(document.geometry(i)).rect_to_display(item.rect)`, `i` = displayed index);
   the stepper renders a small alpha PNG (blank `side x side` page, same `MARK_PATHS`/`COLORS`/
   width `0.10*side` as bake, `get_pixmap(alpha=True)` at 3x) as an `ImageBlock` at `box`.
3. **No text layer.** Non-whitespace characters of the snapshot (typed text counts) < 20 →
   `export.no_text`; with whiteouts in the job → `export.empty` (text was covered).
4. **Threading (round 2).** Phase A, GUI thread: `ExportStepper` (`QObject`, single-shot 0 ms
   `QTimer`, as `RenderQueue`) opens the snapshot, then does ONE page (with its marks) per tick;
   the event loop runs between ticks, so viewer and progress dialog stay responsive. Determinate
   `QProgressDialog` (pages) with Cancel; Cancel and the 60 s limit (`Guard`) are checked before
   every tick and between table/image steps. PyMuPDF is never used off the GUI thread.
   Phase B, worker: `QRunnable` `ExportWriteWorker` gets the finished `ExportContent` (frozen
   dataclasses of str/bytes/numbers, no PyMuPDF objects), builds the bytes, verifies, then
   `atomic_write_bytes`; result by queued signal; `threading.Event` cancel is checked before the
   write. Writers: python-docx, openpyxl, own ODF writer on `zipfile` (no odfpy, no LibreOffice).

## Changes

New package `pdf_signer/core/export/` (each file <= 300 lines):

- `__init__.py`: public API. `limits.py`: constants and `Guard` (deadline + cancel; `check()` raises).
- `model.py`: frozen `Run(text, bold, italic, size)`, `Paragraph(runs)`, `ImageBlock(data, ext,
  width_pt, height_pt)`, `TableBlock(rows)`, `PageContent(width_pt, height_pt, blocks)`,
  `ExportContent(pages, skipped_images, skipped_tables)`.
- `extract.py`: `Extractor` (GUI thread). `marks.py`: `render_mark(spec) -> ImageBlock` (GUI).
- `text_clean.py`: `clean_text(s)` drops C0 controls except tab, lone surrogates, U+FFFE/U+FFFF,
  NUL; collapses whitespace; caps a paragraph at 100,000 chars, a cell at 32,000.
- `write_docx.py`, `write_xlsx.py`: `build_docx(content)`, `build_xlsx(content, sheet_prefix)`.
  `write_odf.py`, `write_odf_xml.py`: `build_odt`, `build_ods(content, sheet_prefix)`, helpers.
- `verify.py`: `verify_package(path, fmt)`: valid zip, `testzip` clean, required parts (docx
  `word/document.xml`; xlsx `xl/workbook.xml`; odf `mimetype` first, `content.xml`), else
  `ExportError("export.failed")`.

New UI: `ui/export_dialog.py` (`ExportDialog`), `ui/export_actions.py` (`ExportActions`),
`ui/export_stepper.py` (`ExportStepper`), `ui/export_worker.py` (`ExportWriteWorker`,
`ExportOutcome`). Changed files:
- `pdf_signer/ui/main_window.py`: `self.exporting = ExportActions(self)`; action `export`
  enabled with the other document actions (`main_window.py:150`). `strings/en.py`, `ru.py`: keys.
- `pyproject.toml`: `python-docx==1.2.0`, `openpyxl==3.1.5`, `lxml==6.2.1`, `et-xmlfile==2.0.0`,
  `typing_extensions==<latest exact>`; the same in `packaging/constraints-windows.txt`,
  `constraints-macos.txt`.
- `packaging/bundle_build.py`: `verify_resources` requires `docx/templates/default.docx`; add
  `packaging/hooks/hook-docx.py` (`collect_data_files("docx")`) and `hook-openpyxl.py` only if
  the bundle lacks them. Bundle stays below `MAX_SIZE` (450 MiB); report it.
- `THIRD_PARTY.md`: python-docx, openpyxl, et-xmlfile (MIT), lxml (BSD-3-Clause),
  typing_extensions (PSF-2.0); check installed metadata.
- `docs/architecture.md`: dependency row, `core/export`. `docs/acceptance.md`: row for 3.10 and a
  live-check line. `tests/ci_screenshots.py`: `export-dialog` light and dark. Test 10: hook.

## Interfaces

```python
class ExportFormat(StrEnum):  # value = file suffix: DOCX, XLSX, ODT, ODS
class ExportError(Exception):  # .key is a translation key
class ExportCancelled(Exception)
@dataclass(frozen=True, slots=True)
class MarkSpec: page_index: int; kind: Kind; color: str; box: tuple[float, float, float, float]
@dataclass(frozen=True, slots=True)
class ExportJob:  # data = baked snapshot; sheet_prefix = tr("export.page_label") with "{n}"
    data: bytes; marks: tuple[MarkSpec, ...]; had_whiteouts: bool
    fmt: ExportFormat; sheet_prefix: str
class Extractor:  # GUI thread only; owns the snapshot pymupdf.Document
    def __init__(self, job: ExportJob, guard: Guard)  # opens the snapshot
    pages_total: int
    def step(self) -> bool  # one page and its marks; True when finished
    def content(self) -> ExportContent  # final checks (decision 3, Extraction end)
    def close(self) -> None  # idempotent
@dataclass(frozen=True, slots=True)
class ExportResult: data: bytes; skipped_images: int; skipped_tables: int
def build_export(content, fmt, sheet_prefix, guard) -> ExportResult  # pure Python, worker
def write_export(result: ExportResult, fmt: ExportFormat, target: Path, *, private: bool) -> None
```
`write_export` calls `fsutil.atomic_write_bytes(target, data, mode=0o600 if private else None,
verify=lambda p: verify_package(p, fmt))` (`private` = `document.was_encrypted`, as `save_pdf`);
`OSError` → `ExportError("export.write_failed")`. `ExportWriteWorker.run`: `build_export`, check
`cancel`, `write_export`; emits one `ExportOutcome(result, error_key, cancelled)`. `ExportStepper` emits `progress(int, int)`,
`finished(ExportContent)`, `failed(str key)`, `cancelled()`; an exception in a tick is mapped to
a key, closes the snapshot and stops the timer.
`ExportActions.export()` (GUI thread): return if no document, `converting.busy` or an export
runs; `window.editing.finish_edits()`; `ExportDialog` (radios Word .docx / Excel .xlsx /
LibreOffice Writer .odt / LibreOffice Calc .ods, default Word; plain-text labels `export.note`
and `export.whiteout_warning`; Export/Cancel; the note does NOT say added items are left out).
Then `QFileDialog.getSaveFileName(..., options=DontUseNativeDialog)` with default
`<source stem>.<suffix>` next to the source (`Path.home()` for an unsaved converted document).
The path comes only from this dialog. Its resolved path and file identity must differ from the
source. A name without the format suffix gets it appended (`a.pdf` → `a.pdf.docx`); if the
changed name exists, ask to overwrite (as `save_actions.py:100`). Then: page
count check, bake (decision 1), build `ExportJob`, start the stepper; on `finished` start the
write worker. Success: status bar `export.done`; skipped counts > 0 → `QMessageBox.information`
with `export.done_skipped`. Limits (`limits.py`):
- 500 pages (`document.page_count`, before bake) → `export.too_many_pages`.
- `export.too_large`: snapshot > 200 MiB, text > 5,000,000 chars, cells > 200,000, output > 256 MiB.
- 60 s (`time.monotonic`, stepper start to end of write) → `export.timeout`; checked between ticks
  and steps, not inside one MuPDF call.
- Skipped and counted: images beyond 2,000, each > 50 MP, beyond 150 MiB in total; tables beyond
  50; a page with > 20,000 drawings (no table detection); blocks beyond 5,000 per page.

## Extraction (`extract.py`)

Per `Extractor.step()` = one page (`guard.check()` before each page, table, image). Failures
`pymupdf.mupdf.FzErrorBase`, `RuntimeError`, `ValueError` → `export.failed`; `MemoryError` →
`export.too_large`.
1. Text: `page.get_text("dict", flags=TEXTFLAGS_TEXT)`. One block = one paragraph (lines joined
   with a space); spans become runs (bold flag 16, italic 2, size to 0.5 pt, clamped 6..72).
2. Tables: if the drawings guard allows, `page.find_tables()`; keep tables with >= 2 rows and
   columns; cells from `table.extract()`. Text blocks overlapping a kept table by >= 50% leave
   the paragraph flow.
3. Images: GUI-thread preflight before bake and extraction checks image/mask dimensions, bits and
   counts from PDF objects. Inline or uninspectable encodings raise `export.image_preflight`.
   After preflight, hash base pixels to find unmasked xrefs and call `doc.extract_image(xref)`.
   Masked placements use their own paint's alpha, since identical pixels can have different masks.
   PNG/JPEG stay encoded when possible. Convert CMYK, masks and rotated images as needed.
   Undecodable images are skipped and counted.
4. Marks of the page are added as `ImageBlock`s (decision 2).
5. Blocks of a page sorted by `(round(y0, 1), x0)`; one `PageContent`.
At the end (`content()`): no-text check (decision 3); nothing at all → `export.empty`; xlsx/ods
with no tables → `export.no_tables`. No file is written then.

## Writers

- **docx**: `docx.Document()`, first page size, 0.75 inch margins; runs with bold, italic,
  size; `add_picture(BytesIO, width=Pt(min(width, content width)))`; "Table Grid" tables.
- **xlsx**: `openpyxl.Workbook()`; one sheet per page with tables, named from `sheet_prefix`
  (<= 31 chars, no `[]:*?/\`); tables stacked with one empty row. EVERY value a string with
  `cell.data_type = "s"` set explicitly (`=`, `+`, `-`, `@` stay inert).
- **odt/ods**: ZIP, `mimetype` first and `ZIP_STORED`, then `META-INF/manifest.xml`,
  `content.xml`, `styles.xml`, `meta.xml`, odt `Pictures/imageN.<ext>`. Text via `escape`,
  attributes via `quoteattr`; images as `draw:frame` (as-char). ods: one `table:table` per page,
  cells `office:value-type="string"`. Part names are ours, never taken from the PDF.

## Translation keys (ru and en, same set)

`export`, `export.title`, `export.format.*`, `export.filter.*` (docx, xlsx, odt, ods),
`export.note` (layout approximate; scans not recognised), `export.whiteout_warning` ("Whiteout is
not redaction; covered content may still appear."), `export.progress`, `export.cancelled`,
`export.done`, `export.done_skipped` ({images}, {tables}), `export.page_label` ("Page {n}");
errors `export.no_text` ("This PDF has no text layer; it looks like a scan. Recognise it first
with an external program such as OCRmyPDF, then export."), `export.empty`, `export.no_tables`,
`export.too_many_pages`, `export.too_large`, `export.timeout`, `export.failed`,
`export.write_failed`, `export.whiteout_fallback`. Errors via `window._open_error(key)`.

## Behaviour on failure

- Any error or cancel: nothing written; `atomic_write_bytes` removes its staging file and keeps an
  existing target unchanged (also when `os.replace` or `fsync` fails). In phase A the stepper
  closes the snapshot, timer and progress dialog. Cancel is impossible after the write starts.
- Second export refused while one runs; closing the app stops the stepper and sets cancel for the
  write worker, waiting up to 3 s, like `ConvertActions.shutdown`.
- Same target again gives an equal-content file. Source PDF and open document unchanged (no
  reload, undo stack untouched; `bake` works on a copy).
- Unexpected exceptions: logged without traceback and path (as `convert_worker.py`),
  `export.failed`. Every PyMuPDF/lxml/openpyxl failure maps to a key.
- Residual risk: one MuPDF call (`find_tables`, `bake`) cannot be interrupted and blocks the GUI
  while it runs; the 60 s limit is checked between steps.

## Tests (`tests/test_export_*.py`, each <= 300 lines, node IDs <= 200 chars)

Helper builds a text PDF with paragraphs, an image and a ruled table.
1. Read-back per format (driven page by page through `Extractor`): docx (python-docx: paragraphs
   in order, `inline_shapes`, table cells); xlsx (openpyxl: values, all `data_type == "s"`);
   odt/ods (`zipfile` + `xml.etree`: text, `draw:image`, cells, `mimetype` first, stored).
2. Whiteout and added items: covered words (also partly), image and cell absent; rotated page;
   deletion and reordering; typed text and date as text; signature with transparent background
   as an image with alpha; a mark as an image at the right place, also rotated;
   `WhiteoutFallback` → `export.whiteout_fallback`, no file.
3. Scan → `export.no_text` (ru and en via UI); no tables to xlsx → `export.no_tables`; all text
   whiteouted → `export.empty`; no file in each case.
4. Security: `=1+1`, `@SUM(A1)`, `+cmd`, `-2` stay strings in xlsx and ods; control chars, NUL,
   lone surrogates do not crash any writer; `<`, `&`, `"` survive in odf and sheet names.
5. Hostile: 501 pages; snapshot over limit (patched small); 3,000 images and 60 tables; timeout
   with patched clock; huge image dimensions; truncated and garbage PDF → clear error.
6. Cancel before start, between pages and before the write → no file, snapshot closed; UI cancel
   shows `export.cancelled`. The event loop runs between ticks; `Extractor.step` runs on the
   main thread and `build_export` on a worker (assert `threading.current_thread()`).
7. Write failure: patch `os.replace`, then `os.fsync` → `export.write_failed`, no `.tmp`, existing
   target keeps its bytes; verify failure the same. POSIX: new file 0o600, existing mode kept,
   encrypted source 0o600.
8. Source safety: PDF bytes and mtime, `order`, undo stack, `isClean()`, overlay items unchanged;
   target never ends in `.pdf`.
9. UI: menu entry only with a document; radios, note, warning in ru and en; end-to-end export
   with the file dialog patched; busy refusal; ru/en key sets equal.
10. Packaging: pins in `pyproject.toml` and both constraints files match; `THIRD_PARTY.md`
    lists them; `verify_resources` requires the docx template. Built app: a test-only hook in
    the style of the existing smoke hooks (read `tests/ci_smoke_built.py`) runs ONE export (tiny
    bundled PDF to docx and xlsx, through the stepper) inside the frozen app, exits non-zero on
    failure. No user-visible option or flag; the output path comes from the smoke script.
    `.github/workflows` stays with the orchestrator. More than a few lines in the app → `needs_human`.
11. Screenshots: `export-dialog` light and dark from CI.
User check: open the four exported files of a real PDF (with signature and typed text) in Word,
Excel, LibreOffice; import in Google Docs/Sheets.

## Risks

- Whiteout is not redaction: text inside images and what `bake` cannot remove can appear; the
  dialog warns, the docs state it. Same guarantees as Save. Marks are small images, not vectors; positions approximate. `bake` and one page step run on the
  GUI thread (as Save); a huge single page can freeze the window briefly. Tables are heuristic.
- lxml adds a native binary (5-10 MB); the 450 MiB check protects. python-docx data files are the
  likeliest PyInstaller failure. Fallback: own docx/xlsx writers (Ask first).
- Accepted residual risk (user, 2026-12-01): if someone else changes the destination's Windows
  permissions during the seconds an export overwrites it, the new file gets the permissions captured at the start.

## Ask first (developer stops with `needs_human`)

- Another dependency or pin; a missing Python 3.14 wheel; `.github/workflows`; a user-visible
  flag, setting or stored data; changes to `atomic_write_bytes`, save, bake, convert;
  `bake` with `raster_pages`; PyMuPDF off the GUI thread.

## Steps (one developer round)

1. Dependencies: pins, constraints, install, `THIRD_PARTY.md`; imports work; gate green.
2. `core/export` (all files above); tests 1-8.
3. UI: strings, dialog, actions, stepper, worker, menu; test 9.
4. Packaging: hooks, `verify_resources`, built-app hook (10); screenshots (11); docs.
5. Full suite, ruff and mypy clean on Linux; the orchestrator pushes.
