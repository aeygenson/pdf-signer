# Tester notes, task-011 round 1

Read: design/task-011.md, developer notes, open_events.py, zip_bounds.py, convert_archive.py diff, app.py diff, ci.yml.

Ran (venv python from main checkout, PYTHONPATH=worktree, because that venv has no editable install of this tree):
`PDF_SIGNER_REQUIRE_LIBREOFFICE=1 pytest -q -ra` -> 522 passed, 10 skipped (all skips are OS/desktop-gated or sandbox network namespace; reasons legitimate).
Without PYTHONPATH test_ci_screenshots fails (ModuleNotFoundError): environment only; CI does `pip install -e`.
Weakened-check signs: the noqa/skip lines carry rule IDs and reasons (Qt override, import after home isolation, native capture only in CI). Fine.

Mutation (temp copy, deleted): off-by-one on entry_limit/directory_limit in zip_bounds survived the existing tests (they only failed through other checks); `_pending < 9` was caught.
Added 3 tests to tests/test_zip_bounds.py (entry limit alone, directory limit alone, inclusive size limit). They kill the mutants; gate and file still green (17 passed in zip_bounds + code_quality).

Not tested: Windows/macOS real-OS tests, screenshots on cocoa/windows, the workflow itself (CI only; text checks in test_ci_workflow pass). Action SHAs unverified offline.
