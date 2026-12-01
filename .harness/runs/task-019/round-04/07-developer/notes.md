# Task 019 round 4 developer handoff

## Reviewed

Read the approved task design, product specification, architecture, acceptance
row, Python guidelines, and prior handoffs. Checked the extractor text
prerequisite, drawing budget, page-local skip path and export probes in source.

## Changed

- `tests/test_export_round4_probes.py` now gives both ruled-page fixtures more
  than 20 non-whitespace characters. The original DOCX and ODT cases failed
  with `export.no_text` before the fixtures could verify the intended result.
  Both now check that the output exists and one page had table detection skipped.
- Kept the 20-second bound and temporary-file cleanup assertions on the dense
  grid with 1,500 rules per axis. Moved its exception assertion outside the
  handler to fix Ruff PT017 and applied Ruff's formatting.
- The rectangle-table probe still checks both sentinel values for the two 15×5
  tables on one page. It now also checks the corner values of a single 30×8
  table through XLSX read-back.

## Verification

- Before editing, the round 4 probes reported 2 failed and 2 passed. Ruff
  reported two PT017 diagnostics on the exception assertion and requested
  formatting for the probe file.
- `python -m pytest -q tests/test_export_round4_probes.py tests/test_code_quality.py`
  reported 11 passed. The gate checks Ruff, formatting, node ID length and
  mypy for Linux, Windows and macOS.
- `python -m pytest -q tests/test_export_round3_probes.py tests/test_export_round4_probes.py tests/test_export_security.py --durations=15`
  reported 13 passed and one native Windows ACL skip. The hostile test took
  0.12 s including fixture generation.
- `CI=true PDF_SIGNER_REQUIRE_LIBREOFFICE=1 QT_QPA_PLATFORM=offscreen python -m pytest -q -ra --tb=short -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true`
  reported 1,010 passed and 20 skipped in 196.17 s. Skips cover native Windows
  or macOS, the opt-in desktop session and two network namespace probes
  unavailable in this environment.
- `python -m ruff check pdf_signer tests packaging`,
  `python -m ruff format --check pdf_signer tests packaging` and
  `git diff --check` passed.
- PyInstaller built a 343,599,027-byte Linux bundle using
  `packaging.bundle_build.freezer_args`. Resource validation and the CI export
  smoke helper passed with `PYTHONPATH` unset for the frozen process. The helper
  verified both the DOCX and XLSX ZIP packages.
- `PYTHONPATH=. python tests/ci_screenshots.py --expect-platform offscreen --out <tmp>`
  produced both export dialog themes under
  `/tmp/task019-r4-handoff-shots-pL6iXJ9w`. The initial direct invocation
  needed the workspace on the import path for this virtual environment.

## Checks and review

This round added no skips, suppressions or stubs. Existing export suppressions
cover untyped openpyxl imports and its writer base, the approved cancellation
class name, deferred writer imports, traceback privacy, generated test XML,
MuPDF positional arguments, AppKit selectors and fixed subprocess calls. The
Windows ACL test requires native Windows. The verifier handles
`NotImplementedError` from ZIP compression, and the launcher smoke branch
exercises the frozen export.

For review, verify that the two document formats count the page-local skip
and that the text-rich fixtures exercise the drawing budget independently of
scan detection.

## Pending acceptance

The orchestrator owns CI on Linux, Windows and macOS arm64, native screenshot
artifacts and Package on Windows and macOS arm64. Linux uses the approved
source installer. Human acceptance remains pending.

## Noticed, not touched

No additional out-of-scope findings.
