# Task 019: export PDF to Word, Excel and open formats (plan item 14)

Decisions already taken by the user (2026-12-01): python-docx + openpyxl (exact pins) and our
own ODF writer; whiteout handled as "export as shown, leave out covered content, show a
warning"; limits and the "layout is approximate" note as proposed in round 1.

## Goal

«Файл → Экспорт…» (File → Export…) saves the open text PDF as `.docx`, `.xlsx`, `.odt` or `.ods`.
Word/LibreOffice Writer files get text, paragraphs, images and simple tables; Excel/Calc files
get the tables found in the PDF, one cell per table cell. A scan gets a clear message
(no text layer, use OCRmyPDF first). The source PDF is never changed. The dialog says the
layout is approximate and that whiteout is not redaction.

## Out of scope

- OCR; layout fidelity (columns, floating text, fonts other than bold/italic/size); headers,
  footers, lists, hyperlinks, form fields, annotations; number/date detection in cells
  (all cells are text); Google formats; a new setting; any change to save, bake or convert.
- Overlay items other than whiteouts (typed text, signatures, marks) are NOT exported. The
  dialog note says "Added signatures and text are not included." Stated here as a decision.
- Redaction. Whiteout stays a visual cover.

## Decisions

1. **Source = the document as shown.** GUI thread snapshots `document.export_bytes()` (page
   order, deletions and rotation already applied in the open document), `document.order`, and
   the whiteout rectangles from `window.pages.editing_overlay.model.items()` (kind
   `Kind.WHITEOUT`, canonical page coordinates, keyed by source page index). Nothing is
   baked or saved. The worker opens its own `pymupdf.Document` from the bytes (PyMuPDF objects
   are not thread-safe, architecture.md); the GUI document is never touched by the worker.
2. **Whiteout rule.** Content is left out when at least 50% of its box is covered by the union
   of the page's whiteouts: a text span, a line when all its spans go, an image, a table cell
   (its text is emptied), a whole table when 50% of the table box is covered. Whiteout rect is
   mapped with `pymupdf.Rect(item.rect) * page.rotation_matrix` into page space
   (extraction coordinates are in rotated page space; bake uses unrotated rects, so a
   rotated-page test is required). The dialog always shows one line:
   `export.whiteout_warning` ("Whiteout is not redaction; covered content may still appear.").
3. **No text layer.** Count non-whitespace characters over the exported pages BEFORE the
   whiteout filter. Fewer than 20 → `ExportError("export.no_text")`.
4. **Writers.** docx: python-docx. xlsx: openpyxl. odt/ods: own writer on `zipfile` and
   `xml.sax.saxutils` (no odfpy, no LibreOffice at run time).
5. **Threading.** Same pattern as `ui/convert_actions.py`: a `QRunnable` worker, indeterminate
   `QProgressDialog` with Cancel, `threading.Event` for cancel, result by queued signal.

## Changes

New package `pdf_signer/core/export/` (each file <= 300 lines, aim ~150):

| File | Content |
|---|---|
| `__init__.py` | public API (below), re-exports |
| `model.py` | neutral frozen dataclasses: `Run(text, bold, italic, size)`, `Paragraph(runs)`, `ImageBlock(data: bytes, ext, width_pt, height_pt)`, `TableBlock(rows: tuple[tuple[str, ...], ...])`, `PageContent(width_pt, height_pt, blocks)`, `ExportContent(pages, skipped_images, skipped_tables)` |
| `limits.py` | constants (below) and `Guard` (deadline + cancel event; `guard.check()` raises) |
| `cover.py` | `covered_fraction(box, rects) -> float` (union area by coordinate compression, <= 200 rects per page, extra rects ignored: fraction is then a lower bound, noted) |
| `extract.py` | PyMuPDF to `ExportContent` (steps in "Extraction") |
| `text_clean.py` | `clean_text(s)`: drop C0 controls except tab, lone surrogates, U+FFFE/U+FFFF, NUL; collapse whitespace runs to one space; cap a paragraph at 100,000 chars and a cell at 32,000 |
| `write_docx.py` | `build_docx(content) -> bytes` |
| `write_xlsx.py` | `build_xlsx(content, sheet_prefix) -> bytes` |
| `write_odf.py`, `write_odf_xml.py` | `build_odt(content) -> bytes`, `build_ods(content, sheet_prefix) -> bytes` and XML helpers |
| `verify.py` | `verify_package(path, fmt)`: valid zip, no bad member (`testzip`), required parts present (docx `word/document.xml`; xlsx `xl/workbook.xml`; odf `mimetype` first and equal to the right media type, `content.xml`), else `ExportError("export.failed")` |

New UI files (each <= 300 lines): `ui/export_dialog.py` (`ExportDialog`), `ui/export_actions.py`
(`ExportActions`), `ui/export_worker.py` (`ExportWorker`, `ExportOutcome`).

Changed files:
- `pdf_signer/ui/main_window.py`: create `self.exporting = ExportActions(self)` next to the
  other action owners; the action `export` is enabled with the other document actions
  (see `main_window.py:150`).
- `pdf_signer/strings/en.py`, `ru.py`: the keys below (both languages, same key set).
- `pyproject.toml`: add `python-docx==1.2.0`, `openpyxl==3.1.5`, `lxml==6.2.1`,
  `et-xmlfile==2.0.0`, `typing_extensions==<latest exact on PyPI>` (python-docx needs it).
- `packaging/constraints-windows.txt`, `constraints-macos.txt`: same pins.
- `packaging/bundle_build.py`: `verify_resources` also requires the python-docx default
  template (`docx/templates/default.docx`) in the bundle; add `packaging/hooks/hook-docx.py`
  (`collect_data_files("docx")`) and `hook-openpyxl.py` only if the build does not already
  collect them (check the built bundle, do not guess). Bundle size must stay below
  `MAX_SIZE` (450 MiB); report it.
- `THIRD_PARTY.md`: python-docx (MIT), openpyxl (MIT), et-xmlfile (MIT), lxml (BSD-3-Clause),
  typing_extensions (PSF-2.0). Check the licences in the installed metadata, not from memory.
- `docs/architecture.md`: dependency table row and the `core/export` module list.
- `docs/acceptance.md`: row for design.md 3.10 (tests below, and a live-check line: open the
  four outputs in Word/Excel/LibreOffice; Google Docs/Sheets import).
- `tests/ci_screenshots.py` and its test: capture `export-dialog` light and dark with the
  same helper as the share menu; the PNG names follow the existing pattern.

## Interfaces

```python
class ExportFormat(StrEnum):  # value = file suffix without dot
    DOCX = "docx"; XLSX = "xlsx"; ODT = "odt"; ODS = "ods"

class ExportError(Exception):      # .key is a translation key
class ExportCancelled(Exception): ...

@dataclass(frozen=True, slots=True)
class ExportJob:
    data: bytes                              # document.export_bytes()
    order: tuple[int, ...]                   # displayed source page indexes
    whiteouts: Mapping[int, tuple[Rect, ...]]  # source index -> canonical rects
    fmt: ExportFormat
    sheet_prefix: str                        # tr("export.page_label") with "{n}"

@dataclass(frozen=True, slots=True)
class ExportResult:
    data: bytes
    skipped_images: int
    skipped_tables: int

def export_document(job: ExportJob, cancel: Event) -> ExportResult
def write_export(result: ExportResult, fmt, target: Path, *, private: bool) -> None
```

`write_export` calls `fsutil.atomic_write_bytes(target, data, mode=0o600 if private else
None, verify=lambda p: verify_package(p, fmt))`; `private` is `document.was_encrypted`
(same rule as `save_pdf`). It maps `OSError` to `ExportError("export.write_failed")`.
`ExportWorker.run` does export, then checks `cancel`, then `write_export`; emits one
`ExportOutcome(result: ExportResult | None, error_key: str | None, cancelled: bool)`.
Cancel after the commit point is not possible; the check is right before the write.

`ExportActions.export()` (GUI thread): return if no document or `converting.busy` or an
export is running; `window.editing.finish_edits()`; show `ExportDialog` (format radio buttons
Word .docx / Excel .xlsx / LibreOffice Writer .odt / LibreOffice Calc .ods, default Word;
note label `export.note`; warning label `export.whiteout_warning`; Export and Cancel
buttons; plain-text labels); then `QFileDialog.getSaveFileName(..., options=DontUseNativeDialog)`
with default name `<source stem>.<suffix>` next to the source (or `Path.home()` for an
unsaved converted document) and one filter for the chosen format. The path comes only from
this dialog. If the name lacks the format's suffix it is appended (`a.pdf` becomes
`a.pdf.docx`), so the target never has the `.pdf` suffix and can never be the source; if the
changed name exists, ask to overwrite (same as `save.py` flow). Then snapshot (decision 1),
build `ExportJob`, start the worker. On success: status bar `export.done`; if skipped counts
are non-zero a `QMessageBox.information` with `export.done_skipped`.

Limits (constants in `limits.py`):

| Limit | Value | When exceeded |
|---|---|---|
| pages exported | 500 | `export.too_many_pages` before any work |
| snapshot bytes | 200 MiB | `export.too_large` |
| time | 60 s (`time.monotonic` deadline) | `export.timeout` |
| text characters, all pages | 5,000,000 | `export.too_large` |
| images per export | 2,000 | extra images skipped, counted in `skipped_images` |
| image decoded size | 50 megapixels each, 150 MiB bytes in total | image skipped, counted |
| tables per export | 50 | extra tables skipped, counted in `skipped_tables` |
| cells per export | 200,000 | `export.too_large` |
| drawings per page | 20,000 | table detection skipped on that page (counted as skipped table) |
| output bytes | 256 MiB | `export.too_large` |

## Extraction (`extract.py`)

Per displayed page `source` in `order` (call `guard.check()` before each page and each table
or image):
1. `page = doc[source]`; open failures and `pymupdf.mupdf.FzErrorBase`, `RuntimeError`,
   `ValueError`, `MemoryError` become `ExportError("export.failed")` (`MemoryError`:
   `export.too_large`).
2. Text: `page.get_text("dict", flags=TEXTFLAGS_TEXT)` without images (`TEXT_PRESERVE_IMAGES`
   off). One text block = one paragraph; the lines of a block are joined with one space;
   spans become runs (bold = flag bit 16, italic = bit 2, size rounded to 0.5 pt, clamped
   6..72). Whiteout filter by decision 2; blocks with no text left are dropped.
3. Tables: if the drawings guard allows, `page.find_tables()`; keep tables with >= 2 rows and
   >= 2 columns; cells from `table.extract()`; per-cell box from `table.rows[r].cells[c]`
   (a `None` box means a merged cell: not tested). Text blocks whose box overlaps a kept table
   by >= 50% are removed from the paragraph flow (the table holds that text).
4. Images: `page.get_image_info(xrefs=True)` (no bytes) gives bbox, width, height, xref;
   limits are checked on that metadata; only accepted images call `doc.extract_image(xref)`.
   `png` and `jpeg` bytes are used as is; any other format (and anything with an alpha mask or
   CMYK) goes through `pymupdf.Pixmap(doc, xref)` converted to RGB and `tobytes("png")`.
   An image that cannot be decoded is skipped and counted. Images covered by whiteout are
   dropped without counting.
5. Order: all blocks of a page sorted by `(round(y0, 1), x0)`; one `PageContent`.
Page and block counts per page above 5,000 blocks: the rest of the page is skipped and counted
as skipped (not silent: shown in `export.done_skipped`).
After the loop: no text layer check (decision 3), then "empty" check: no paragraph, table or
image at all (for example everything under whiteout) → `export.empty`; for xlsx/ods with no
tables → `export.no_tables` (no file written).

## Writers

- **docx**: `docx.Document()`; one section with the first page's size and 0.75 inch margins;
  each `Paragraph` becomes a paragraph with runs (`bold`, `italic`, `font.size`); each
  `ImageBlock` an `add_picture(BytesIO, width=Pt(min(width, content width)))` in its own
  paragraph (aspect kept); each `TableBlock` a `table` with style "Table Grid" and cell texts
  set through `cell.text` (python-docx escapes it; the text was cleaned). No page breaks
  (text reflows). Saved to `BytesIO`.
- **xlsx**: `openpyxl.Workbook()`; one sheet per page that has tables, named
  `f"{sheet_prefix}"` with `{n}` filled (<= 31 chars, no `[]:*?/\`); tables are stacked with
  one empty row between. EVERY value is written as a string with `cell.data_type = "s"` set
  explicitly so a cell such as `=HYPERLINK(...)` or `+cmd` stays inert text (openpyxl turns
  strings starting with `=` into formulas otherwise). Workbook saved to `BytesIO`
  (`write_only` not needed: the cell cap bounds memory).
- **odt/ods**: ZIP with `mimetype` first and stored (`ZIP_STORED`), then
  `META-INF/manifest.xml`, `content.xml`, `styles.xml` (minimal), `meta.xml`, and
  `Pictures/imageN.<ext>` for odt. All text through `xml.sax.saxutils.escape`, attributes
  through `quoteattr`; automatic text styles per unique `(bold, italic, size)`; images as
  `draw:frame` (anchor as-char, `svg:width`/`svg:height` in pt) with `draw:image xlink:href`.
  ods: `table:table` per page (names as for xlsx), `table:table-cell office:value-type="string"`
  with one `text:p`. Fixed ZIP timestamps are not needed.
Only our own generated names go into the package; nothing from the PDF is used as a path or
a part name.

## Translation keys (ru and en; same set in both)

`export` (menu "Export…" / «Экспорт…»), `export.title`, `export.format.docx`, `.xlsx`, `.odt`,
`.ods`, `export.filter.docx`, `.xlsx`, `.odt`, `.ods`, `export.note` (layout approximate;
scans are not recognised; added signatures and text are not included), `export.whiteout_warning`,
`export.progress` ("Exporting {name}…"), `export.cancelled`, `export.done`,
`export.done_skipped` ({images}, {tables}), `export.page_label` ("Page {n}" / «Стр. {n}»),
errors: `export.no_text` ("This PDF has no text layer; it looks like a scan. Recognise it first
with an external program such as OCRmyPDF, then export."), `export.empty`, `export.no_tables`,
`export.too_many_pages`, `export.too_large`, `export.timeout`, `export.failed`,
`export.write_failed`. Errors are shown with `window._open_error(key)`. Gate: strings are
plain text, `Qt.TextFormat.PlainText` for labels.

## Behaviour on failure

- Any error or cancel: nothing is written; `atomic_write_bytes` removes its staging file and
  leaves an existing target unchanged (also when `os.replace` or `fsync` fails).
- Cancel or timeout during extraction or writing: `Guard.check()` raises; no file.
- A second export is refused while one runs (`ExportActions.busy`); closing the app sets the
  cancel event and waits up to 3 s like `ConvertActions.shutdown`.
- Running export again to the same target replaces it with an equal-content file; the source
  PDF and the open document are not modified (no reload, undo stack untouched).
- Unexpected exceptions in the worker: logged without traceback and path (as
  `convert_worker.py`), `export.failed`.
- Hostile PDF: limits above; every PyMuPDF/lxml/openpyxl failure maps to a key. Known
  residual risk: one single MuPDF call on one page (for example `find_tables`) cannot be
  interrupted, so the 60 s limit is checked between steps; the drawings guard reduces the
  worst case. Running the work in a child process is rejected as too large for this task.

## Tests (new files `tests/test_export_*.py`, each <= 300 lines, node IDs <= 200 chars)

Use `pdf_factory`/`scan_factory`/`qtbot` fixtures; add a helper that builds a text PDF with
paragraphs, an image and a ruled table (PyMuPDF `insert_text`, `insert_image`, `draw_rect`/lines).
1. Read-back per format: docx via python-docx (paragraph texts in order, `inline_shapes` count,
   table cell text); xlsx via openpyxl (cell values, all `data_type == "s"`); odt/ods via
   `zipfile` + `xml.etree` (text, `draw:image`, cells, first member is `mimetype` stored).
   Optional real check with LibreOffice headless (skip when absent, like `test_real_libreoffice`).
2. Whiteout: covered words, a covered image and a covered cell are absent; a 40% covered word
   stays; rotated page (90) maps rects correctly; page deletion and reordering are respected.
3. Scan PDF → `export.no_text` (both languages shown through the UI test); PDF with text but
   no tables to xlsx → `export.no_tables`; all text whiteouted → `export.empty`; no file in
   each case.
4. Security: cell text `=1+1`, `@SUM(A1)`, `+cmd`, `-2` stay strings in xlsx and ods; control
   characters, NUL and lone surrogates in PDF text do not crash any writer; `<`, `&`, `"` in
   text and sheet-prefix survive in odf; sheet names are valid.
5. Hostile: 501 pages; snapshot over 200 MiB (limit patched small); 3,000 images and 60 tables
   (skipped counts 1,000 and 10); 60 s limit with patched clock → `export.timeout`; huge
   decoded image dimensions skipped; truncated and garbage PDF → clear error, no crash.
6. Cancel: event set before start and mid-way (hook in `guard`) → `ExportCancelled`, no file;
   UI cancel shows `export.cancelled`.
7. Write failure: patch `os.replace`, then `os.fsync`, to raise `OSError` → `export.write_failed`,
   no partial or `.tmp` file, existing target keeps its bytes; verify failure the same.
   Permissions (POSIX): new file mode 0o600, existing target mode kept, encrypted source →
   0o600.
8. Source safety: PDF bytes and mtime on disk unchanged after export; the open document's
   `order`, undo stack and `isClean()` unchanged; target never has the `.pdf` suffix.
9. UI: menu entry enabled only with a document; dialog radios, note and warning text in ru
   and en; export action end to end with the file dialog patched; busy refusal;
   `tr` key sets equal in ru/en (existing test) .
10. Packaging: `test_packaging_*` checks the new pins in `pyproject.toml` and both constraints
    files match, and that `THIRD_PARTY.md` lists them; `verify_resources` requires the docx
    template. Built-app: the developer reads how `tests/ci_smoke_built.py` drives the app. If
    there is no way to run an export in the frozen app without new behaviour, the bundle check
    (`verify_resources` plus an import check of `docx`, `openpyxl`, `lxml.etree` from the bundle)
    is the built-app proof. A new command-line flag or a self-test mode is Ask first.
11. Screenshots: `export-dialog` light and dark from CI (existing artefact upload).
Only the user can check: open the four exported files of a real PDF in Word and Excel, in
LibreOffice, and import them in Google Docs/Sheets (acceptance.md live checklist).

## Risks

- Whiteout is not redaction: partly covered words, text inside images and text under a cover
  smaller than 50% can appear in the export; the dialog warns and docs state it. Overlay
  items are not exported.
- Table detection on real PDFs is heuristic; wrong splits are expected ("approximate").
- lxml adds a native binary (5-10 MB per platform) to the bundle; the 450 MiB check protects.
  PyInstaller data files for python-docx are the most likely build failure.
- Formula injection in xlsx/ods and invalid XML characters are handled by Decision/Writers
  above and tested.
- A single slow MuPDF call (see failure section).
- Fallback if a pin has no wheel or the build breaks: own writers for docx and xlsx; the
  extraction and model stay (only `write_docx.py` and `write_xlsx.py` change). That change is
  Ask first.

## Ask first (developer stops with `needs_human`)

- Any other new dependency or a different pin; a wheel for Python 3.14 missing on a platform.
- Changes to `.github/workflows`, a new command-line flag or self-test mode in the app, a new
  setting or stored data, a change to `atomic_write_bytes` behaviour or to save/bake.
- Exporting overlay items other than whiteouts.

## Steps (one developer round)

1. Dependencies: pins in `pyproject.toml` and constraints, install, `THIRD_PARTY.md`; confirm
   `python -c "import docx, openpyxl, lxml.etree"` works. Gate and suite still green.
2. `core/export`: model, limits, cover, text_clean, extract, writers, verify, API; unit tests
   for read-back, whiteout, hostile, cancel, write failure (tests 1-8). Builds and runs without UI.
3. UI: strings, dialog, actions, worker, menu entry, `main_window.py`; UI tests (9).
4. Packaging: hooks, `verify_resources`, packaging tests (10); screenshots (11); docs
   (`acceptance.md`, `architecture.md`).
5. Full suite, ruff and mypy gate clean locally on Linux; push is done by the orchestrator.
