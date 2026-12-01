# Task 019, developer round 4

## Read

Read the approved design, human decisions, product and Python guidelines,
architecture and acceptance entries, earlier security and tester handoffs,
the export extractor and probes, and the pinned PyMuPDF table code.

## Changes

- `pdf_signer/core/export/drawing_budget.py` and `extract.py` — the old guard
  counted every copy of a border and every potential path envelope as a
  separate edge when estimating the grid. Count distinct axis coordinates
  for the grid estimate and retain a separate conservative ceiling of
  250,000 candidate edge comparisons. Keep the 20,000-drawing skip and
  localized `export.too_large` refusal before table detection.
- `tests/test_export_round3_probes.py` — use the project's test-module import
  convention so mypy loads the shared helper under one module name.
  All existing probe assertions remain in place.

## Design conflicts settled

- `docs/design/task-019.md:129` caps the final cell count. At
  `docs/design/task-019.md:142`, intermediate grid work is checked before
  calling PyMuPDF. This revision estimates grid points separately from raw
  edge comparisons. Shared rulings can therefore export, with an early
  refusal for pages exceeding either budget.

## Checks

- Before the fix, `python -m pytest -q tests/test_export_round3_probes.py
  tests/test_export_security.py --tb=no` reproduced 4 failures, 4 passes and
  1 Windows-only skip.
- After the fix, the same export probes plus `tests/test_code_quality.py`
  reported 14 passed and 1 Windows-only skip. The gate includes Ruff, format,
  mypy for Linux, Windows and macOS, and test node ID lengths.
- The full Linux suite ran with `CI=true PDF_SIGNER_REQUIRE_LIBREOFFICE=1
  QT_QPA_PLATFORM=offscreen python -m pytest -q -ra -o faulthandler_timeout=180
  -o faulthandler_exit_on_timeout=true` and reported 1,005 passed and 20
  skipped in 192.05 seconds. Skips covered native Windows and macOS tests,
  the opt-in desktop test, and two unavailable network namespace probes.
- On Linux a generated grid with 60 rules on each axis reached table detection
  and completed in 0.348 s with 68,808 KiB process peak RSS in the two-case
  benchmark. At 70 rules on each axis the guard refused it in 0.001 s before
  calling table detection.
- An XLSX read-back probe recovered all 120 cell values from the 20-by-6
  rectangle-per-cell PDF at each of 90, 180 and 270 degrees.
- PyInstaller 6.22.3 built a 343,599,027-byte Linux bundle. Resource validation
  and the frozen DOCX and XLSX smoke passed with `PYTHONPATH` unset.
- `tests/ci_screenshots.py` produced the light and dark export-dialog images
  under offscreen Qt in `/tmp/task019-round4-shots-QNuGqw6l`.
- `git diff --check` passed.

## Check audit

This round added no suppressions, skips or stubs. Existing suppressions cover
the approved cancellation exception name, untyped library interfaces,
deferred imports, protected document data in tracebacks, generated XML,
native positional arguments and AppKit selectors, and fixed subprocess
arguments. The Windows DACL integration test runs where native Windows ACLs
are available. The ZIP verifier catches `NotImplementedError` from unsupported
compression. The launcher and smoke helper exercise frozen export before the
separate ordinary app startup check.

## Review and pending acceptance

Review rectangle-per-cell tables, line-ruled tables, and the pre-detection
refusal for dense grids. The grid estimate uses coordinates from the drawing
scan. The raw pair ceiling also applies when PyMuPDF transforms geometry for
rotated pages.

The orchestrator owns the native CI matrix and Windows/macOS arm64 Package
jobs. Their results, native screenshot artifacts, and human acceptance are
pending. Linux uses the source installer under the approved design.

## Noticed, not touched

No additional out-of-scope findings this round.
