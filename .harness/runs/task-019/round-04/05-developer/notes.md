# Task 019 developer handoff, round 4

## Read

Reviewed the human decision, previous developer, architect, tester and
security handoffs, the task design, product and Python guidelines, the
architecture and acceptance entries, and the extractor, budget and tests.
Checked the pinned PyMuPDF table implementation for path envelopes.

## Changes

- `pdf_signer/core/export/drawing_budget.py` now counts a standalone
  rectangle's four item edges once. It still budgets separately for distinct
  envelopes of other paths. All three existing limits remain at their approved
  values. An over-budget page takes the extractor's existing table-skip path.
- `tests/test_export_security.py` retains the check that the over-budget
  grid never reaches table detection. It also checks the exact skip count,
  retained text and image, and successful real table detection on the next page.
- The prior tester probe and task design remain byte-for-byte unchanged.
  This change adds no suppressions, skips or stubs. The earlier flagged
  `NotImplementedError` is an exception handler for ZIP compression failures.
  The smoke hook is an approved frozen-app export test. Existing suppressions
  and the native Windows-only ACL test remain as previously reviewed.

## Checks

- Before the change, the round 4 probe file reported 3 failed and 1 passed.
  The updated page-local regression separately reproduced `export.too_large`.
- The page-local regression, rectangle-table read-back and dense-line time
  probe reported 3 passed. The timed probe took 0.13 s. A separate 1,500-rules-
  per-axis check with sufficient text verified a skip count of one in 0.009 s.
  The 300-line fixture with sufficient text produced both DOCX and ODT files.
- The round 3 and 4 probes, security tests and gate together reported 14 passed,
  4 failed and 1 Windows-only skip. Both remaining round 4 failures are
  `export.no_text`. The six gate cases had 4 passes (all three mypy platforms
  and the node ID check) and 2 failures (Ruff PT017 and formatting in the
  unchanged tester file). The changed files pass Ruff. `git diff --check`
  and the check for a clean diff on the tester file passed.
- The final full Linux suite ran with `CI=true PDF_SIGNER_REQUIRE_LIBREOFFICE=1
  QT_QPA_PLATFORM=offscreen python -m pytest -q -ra --tb=short
  -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true`.
  It reported 1,005 passed, 4 failed and 20 skipped in 199.50 s. All four
  failures are listed above. Skips were platform, desktop or namespace checks.
- The local PyInstaller build passed resource verification and frozen DOCX
  and XLSX smoke with `PYTHONPATH` unset. The build was 343,599,027 bytes.

## Decision needed

1. The round 4 tester identified the refusal caused by the drawing guard, and
   the human approved changing that rule to a page-local skip. That behavior
   is verified. The two remaining probes use only six text characters
   (`tests/test_export_round4_probes.py:61`), while decision 3 in
   `docs/design/task-019.md:42` requires at least 20. Recommend authorizing
   at least 20 non-whitespace characters in those fixtures while keeping the
   design rule and the expected successful document exports.
2. An unchanged probe cannot pass the current gate. Recommend authorizing
   the PT017 correction at `tests/test_export_round4_probes.py:51` and Ruff
   formatting while retaining the dense-line time and cleanup assertions.

The tester should check that the skip stays page-local and that the text-layer
prerequisite is applied independently of the table budget.

## Pending

Native CI, Package and screenshot artifacts are the orchestrator's checks
and have not been run here. No out-of-scope findings.
