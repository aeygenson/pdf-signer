# Task 17 design: rewrite the legacy exceptions (plan item 12)

## Goal
The suppressions kept in task 4 are removed or justified. `bake`, `verify_stream_text` and
`Settings.load` become small functions with identical behaviour. A post-commit error in
`atomic_write_bytes` is logged, not reported as a failed save. Any error after the file is
saved is shown as a warning that says the file was saved. App-owned boolean flags become
keyword-only. `docs/python-guidelines.md` is true again.

## Out of scope
No behaviour change except post-save warnings. No new dependency, no CI change, no change to
`LibraryStorage.__init__`. No split of the other three `PLR0915` tests (see Changes 6). No
redesign of the whiteout audit; whiteout stays a visual cover, not redaction.

## Order of work (one developer round)
1. Characterization tests (green on the OLD code, committed first).
2. Split `Settings.load`, `verify_stream_text`, `bake`; re-run all tests after each split.
3. fsutil + UI post-save warning. 4. Keyword-only flags. 5. Test split. 6. Docs table.

## Changes

### 1. `settings.py` `Settings.load` (C901, TRY004, TRY301)
Planned shape (module-level `_CHECKS` replaces the local `checks` dict, same lambdas):
- `load()`: choose path, `settings = cls()`, then `try: data = _read_object(path, app_path=...)`;
  `broken = settings._apply(data)`; handlers: `FileNotFoundError` -> `return settings`;
  `(ValueError, TypeError, RecursionError)` -> `broken = True`; `OSError` -> log "Could not read
  settings"; then `if broken: _back_up(path)`; then `settings._normalize()`; return.
- `_read_object(path, *, app_path) -> dict[str, object]`: `ensure_private_dir(path.parent,
  create=False)` if app_path else `ensure_safe_parent(path, create=False)`; `json.loads(read_text
  utf-8)`; non-dict -> `raise TypeError("Expected an object")` (fixes TRY004; a raise in a helper
  is not TRY301). Same order as now: directory check before the read.
- `_apply(self, data) -> bool` (True = broken): loop as now, key order kept; `window` goes to
  `_apply_window(self, value) -> bool` (non-dict -> broken; per dimension: unknown name accepted
  with any value, `w`/`h` need `int` (not bool) in 1..16777215, else broken and not stored);
  unknown key -> `_extra`; known key valid -> `setattr`, else broken.
- `_back_up(path)`: `path.replace(path.name + ".bad")`, `OSError` -> log "Could not back up settings".
- `_normalize()`: dedupe recent files, cap 10, clamp thumbnail size 100..400.
Risk: `TypeError` is now also treated as "broken". json/read_text raise only ValueError/OSError, so
the only new TypeError source is the explicit raise; the characterization test pins that.
A bad value must never leave a half-applied key: `_apply` mutates only after a check passes (as now).
`tests/test_settings_characterization.py` covers invalid JSON/UTF-8, recursion, non-objects, field
boundaries, unknown keys, normalization without backup, missing files, backup failure, unreadable
directories, and the private versus explicit path checks.

### 2. `core/whiteout.py` `verify_stream_text` (C901, PLR0915)
Keep the public signature and the final recursion `return verify_stream_text(cleaned, ...)`.
- `_payload_pages_without_terms(data, whiteouts)`: the `if not terms` branch (returns `(data, set())`
  when no whiteouts, else the interpreted-xref set + `verify_payloads`).
- `_collect_visible(data, terms, whiteouts) -> (visible, visible_by_page, audit_data)`: first `with`.
  KEEP: `set_rotation(0)` on every page; `audit_data = pdf.tobytes()` only when layers exist
  (rotation-0 copy), otherwise the ORIGINAL `data`. Do not "simplify" this.
- `_page_owners(pdf) -> dict[int, set[int]]`.
- `_form_streams(pdf, owners) -> forms`, then `_blank_forms(pdf, forms)` returning `(resources, streams)`
  captured BEFORE the blanking (order matters: read resources/streams, then `update_stream(b" ")`).
- `_page_occurrences(pdf, terms) -> (occurrences, by_contents)`: runs AFTER the forms are blanked.
- `_probe_forms(pdf, streams, resources, owners, terms, occurrences)`: probe page + reload loop.
- `_excess_pages(occurrences, owners, by_contents, visible_by_page, excess) -> (page_counts,
  removable_forms)`: keeps both `SaveError("save.retained_content")` raises.
- tail `_decide(...)`: removable -> `_discard_clipped_forms` -> recursion; no pages -> raise; visible
  repeat on a flagged page -> raise; else `(data, pages | payload_pages)`.
The original payload check and the early return for empty `excess` precede any fallback decision.
Security review compares the audit order and serialized bytes against this sequence.
Pinning tests (`tests/test_whiteout_stream_characterization.py`, call `verify_stream_text`
directly on `bake` inputs, assert returned pages / raised key / returned bytes identity): no terms and
no whiteouts -> `(data, set())` same object; no terms with whiteouts and a payload carrying nothing;
terms found only in a hidden form (fallback pages returned); form clipped under visible text ->
cleaned bytes and recursion result; repeated visible text (no fallback); `retained - visible` empty ->
returns `data` with payload pages; text on a page with no owner/page -> `save.retained_content`;
visible repeat on a flagged page -> `save.retained_content`; layered (OCG off) page with
rotation 90 where the audit bytes differ from `data`; shared contents between two pages (key tuple);
annotation appearance stream owner; payload pages merged into the result. The developer first lists
which of these existing tests already pin each case (tests/test_whiteout_verification.py,
test_whiteout_adversarial2/3, test_whiteout_side_channels.py) and adds only the gaps.

### 3. `core/bake.py` `bake` (C901, PLR0915)
`bake()` keeps its signature and the outer `try/except (RuntimeError, ValueError, OSError,
FzErrorBase) -> SaveError("save.failed")`. Inside, order stays exactly:
`select_form_pages` -> whiteout rects -> covered form objects (flatten only) -> `prepare_forms` ->
`strip_previews` -> `image_fingerprints` -> layered audit -> font name -> page loop -> subset fonts
-> prune resources -> `serialize_form_output` -> `verify_images` + retained-annotation check ->
`verify_stream_text` -> affected-pages decision.
Private helpers (move audit helpers to `core/bake_audit.py` if needed for 300 lines, retaining the logger):
- `_Audit` (slots dataclass, mutable): `terms`, `redacted_images`, `fingerprints`,
  `annotation_objects`, `affected_annotations`. Replaces the five loose sets.
- `_whiteouts_by_page(document, by_page) -> dict[int, list[Rect]]`.
- `_audit_layers(out, whiteouts_by_page, audit) -> set[int]` (returns `layered_pages`).
- `_font_name(out, by_page)`.
- `_bake_pages(out, document, by_page, whiteouts_by_page, raster_pages, images, font_name, audit, known)
  -> bool` (loop) using `_prepare_whiteouts(...)` for the per-page whiteout block and
  `_rasterize_unedited(page)`.
- `_verify_saved(data, whiteouts_by_page, raster_pages, audit) -> set[int]` (affected images).
- `_raise_if_affected(out, affected, affected_images, raster_pages, flatten)`.
Keep `by_page` a `defaultdict(list)` passed unchanged (reads create keys; the font check iterates the
values). Keep `known` one dict shared by all pages. A bare `raise` or `from error` chain must not
change: errors still end as `SaveError("save.failed")` and `WhiteoutFallback` still passes the
`except` untouched (it is a `SaveError`, not in the caught tuple).
Pinning tests (`tests/test_bake_characterization.py`): the save-key for each exit: raster page with
widgets -> `save.whiteout_form` (edited and unedited page); pending redactions -> `save.pending_redactions`;
raster mode with annotation objects still present -> `save.retained_content`; non-flatten plain fallback
with widgets on an affected page -> `save.whiteout_form`; images-only leak -> `WhiteoutFallback` with key
`save.retained_image` and pages; text leak -> `save.retained_content`; raster retry with leak ->
`SaveError` not `WhiteoutFallback`; layered page under whiteout without raster -> fallback pages;
`covered_fields` flatten path prunes resources; unknown signature image -> `save.failed`;
PyMuPDF error -> `save.failed` with only the error type logged (caplog); font name never collides with
existing `ovl`; page rotation restored after bake (rotations 0/90/180/270); output bytes of a fixed
sample equal before/after the split (golden: hash computed on the old code with a fixed PDF, text-only
check on text/pixels, not on raw bytes if PyMuPDF output is not deterministic).

### 4. `core/fsutil.py` `atomic_write_bytes` (PY-ERR-7)
Add `committed = False`, set right after `os.replace` returns. Post-commit rules:
- directory fsync error: already a warning (keep, message unchanged);
- directory `os.close(fd)` error: new `_close_directory(fd)` helper, `OSError` -> `log.warning(
  "Could not close the directory after atomic replacement")`; if the replace itself failed, a close
  error must not hide the replace error (log it, re-raise the original);
- temporary unlink error after commit: log a warning (no file at that name exists after a replace,
  so this is only a permission quirk); before commit unlink errors propagate as now.
Log text carries no path (PY-LOG-3). Tests (`tests/test_fsutil_post_commit.py`): close raises
`OSError` -> returns normally, target has new bytes, no `.tmp`, warning in caplog; fsync raises
(existing behaviour pinned); replace raises -> target unchanged, error propagates, fd still closed
(spy `os.close` called once); replace raises AND close raises -> replace error propagates; unlink
raises after commit -> logged; `save_pdf` end to end with close failing -> no `SaveError`.

### 5. UI: "saved" warning (`ui/save_actions.py`, `strings/en.py`, `strings/ru.py`)
New method `SaveActions._saved_warning(key)`: `QMessageBox` Warning icon, title `save.saved_title`,
text `tr(key)`, one Close button (same shape as `MainWindow._open_error`).
New strings (both languages, key parity test covers them):
- `save.saved_title`: en "PDF saved", ru "PDF сохранён".
- `save.after_error`: en "The PDF was saved, but a step after saving failed. The file on disk is
  complete. Check the open document.", ru "PDF сохранён, но после сохранения произошла ошибка. Файл
  на диске записан полностью. Проверьте открытый документ."
In `write()` after `save_pdf` returns: `PdfDocument.open` failure (`PdfOpenError`) keeps
`save.reload_failed` text (it already says "saved"), shown through `_saved_warning`, returns False as now.
The steps after `set_document` (`add_recent`, `save_settings`, `_refresh_recent`) are wrapped in
`except (OSError, ValueError, RuntimeError)`: log the type name only, `_saved_warning("save.after_error")`,
return True (the file is saved and the saved document is open). No step before `save_pdf` returns
changes. `save.failed` is shown only when the commit did not happen. Residual risk, documented:
a process kill between commit and message leaves a saved file and no message.
`tests/test_save_after_commit_ui.py` covers directory-close success messaging, reload failure with
edits open, and recent-list failure after replacement in both languages.

### 6. Keyword-only flags (PY-DEF-3), app-owned functions
Make keyword-only and update every caller (verified by grep, tests included):
`ask_password(parent, *, wrong)`; `PageView.set_dark(*, dark)` (3 callers in main_window);
`PdfDocument.render(index, scale, *, dark=False, clip=None)` and `render_page(page, scale, *, dark,
clip=None)`; `OverlayInteraction.select(graphic, *, extend=False)`; `finish_text(*, commit)` with
`TextEditor` taking a `FinishText` Protocol (`__call__(self, *, commit: bool) -> bool`) and calling
`finish(commit=...)`; `OverlayGraphic.set_selected(*, selected)`; `ScanPreview.__init__(self, *, checkerboard)`;
`ToolController.activate(kind, *, checked)` (its connect lambda passes `checked=checked`).
Qt-delivered slots `toggle_dark_pages`, `toggle_thumbnails`, `FormActions.toggle`: parameter becomes
`*, enabled`; `viewer_actions.py` and `form_actions.py` connect through `lambda checked: handler(enabled=checked)`
Keep the separate `checked=` adapter in `tools.py`. Update only signature-forced test calls:
`test_password_pdf.py:75,109` (`ask(_parent, *, wrong)`, `lambda *_, **__: ...`), `test_viewer.py:59`
(`*, dark`). Existing call `window.toggle_thumbnails(enabled=False)` already works.
Suppressions that REMAIN (Qt delivers or takes a positional value), reason kept on the line:
`page_view.py` `focusNextPrevChild(forward)` override (FBT001); Qt API calls `blockSignals(...)` x4
(`settings_dialog.py`), `setCollapsible(1, False)` (`main_window.py`), `setProperty(..., True)`
(`themes.py`); expat `Parse(..., True)` (`word_guard.py`); tests: two wheel-event `False` arguments
(`test_viewer.py`, `test_thumbnail_panel.py`). The final grep must find no `FBT00x` noqa other than these.

### 7. Other legacy rows
- Split `test_library_behind_group_writable_ancestors` into setup, account, assertion, and snapshot
  helpers with the same test ID, parameterization and assertion order. Remove PLR0915 suppression.
- Three more `PLR0915` test suppressions exist and are NOT in the table (`test_editing_ui.py:50`,
  `test_open_document_cutout.py:21`, `test_scan_ui.py:17`). They are long UI scenarios; splitting
  them is not required. Add one table row each so the document matches the code.
- PY-DEF-4 `LibraryStorage.__init__`: still applies (`storage.py:60` calls `_load()`, which opens
  SQLite, migrates, recovers). Keep the contract; the row stays, wording checked against the code.
  Moving the load out would change every caller (`Library()` in UI and ~40 tests): a product-level API
  change, not a safe one here.
- Not changed, already justified in code: TRY301 sites in `document.py`, `transfer_io.py`,
  `render_queue.py`, `scan_dialog.py`, `typed_dialog.py`; N818, S, PLC0415, BLE001 lines.
  `Settings.load` TRY004/TRY301 are removed by Changes 1.

### 8. `docs/python-guidelines.md`
Rewrite the three DEF-2 production rows (remove), keep a test row for each remaining `PLR0915` test,
keep PY-DEF-4 row; remove the PY-ERR-7 row and the "Legacy exception" sentence in the PY-ERR-7 rule
cell (the cell also says the close/unlink errors are logged). PY-DEF-3 cell: flags are keyword-only;
the only exception is a parameter or call that Qt or a C library takes positionally, with same-line
suppression and reason. PY-DEF-2 cell unchanged except that no production exception remains.
Rule count stays 77. The final report lists every remaining `noqa` and `type: ignore` with rule ID
and reason (command: `grep -rn "noqa\|type: ignore" pdf_signer tests packaging`).

## Behaviour on failure
Every split keeps the same error keys and exception types; characterization tests pin them. A failed
bake still writes nothing. A failed save still leaves the target untouched and shows `save.failed`.
After commit nothing is rolled back and nothing is called "failed". Running a save twice gives the
same file (unchanged).

## Ask first
New dependency; CI or packaging change; change of `Library()` / `LibraryStorage` signature; any
change of stored settings format; editing an existing test beyond the three signature-forced edits;
a new suppression (needs a reason in the report and the table).

## Gate
`ruff check`, `ruff format --check`, `mypy pdf_signer tests`, full pytest, files <= 300 lines,
test IDs <= 200 chars; installed-app smoke tests untouched; CI and Package on linux, windows,
macos-arm run by the orchestrator.
