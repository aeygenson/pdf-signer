# Tester notes, task-019 round 2

## Read
Design `docs/design/task-019.md`, developer notes, `core/export/*`, existing `tests/test_export_*.py`, deps/pins in `pyproject.toml`, constraints, `THIRD_PARTY.md`.

## Ran
- The project venv lacked python-docx/openpyxl, so I installed the pinned versions into `$TMPDIR` (outside the repo) and used `PYTHONPATH`.
- Export tests: 56 passed, 3 skipped (Windows-only).
- Full suite (`CI=true`, offscreen): all passed, no failures (skips are platform-only).
- `ruff check`, `ruff format --check`, `mypy pdf_signer tests`: clean, including my new file.
- Silenced checks listed by the harness: read each; they have a reason on the line (N818 for the approved exception name, PLC0415 for lazy imports, S314 for test-generated XML, LOG007 to avoid tracebacks with document data). No issue.

## Added
`tests/test_export_tester_probes.py` (12 tests): multi-page text order (docx, odt), xlsx sheets only for pages with tables, Cyrillic/accents in all four formats, ragged/empty cells keep positions, scan with a tiny text layer gives `export.no_text`, A0 page, tiny page, truncated PDFs give only `ExportError`/`PdfOpenError`. All pass.

## Mutation check (temp copy, deleted)
Changed the no-text threshold in `extract.py:254` from `< 20` to `< 1`: the pre-existing tests still passed; my new scan test failed. So the threshold is now covered.

## Observations (not issues)
- A page larger than the area cap (e.g. 14400x14400 pt) gives `export.too_large`: a bounded, clear refusal, consistent with the hostile-PDF requirement.

## Not tested
Opening files in real Word/Excel/LibreOffice/Google Docs, PyInstaller build, CI on Windows/macOS (orchestrator's job).
