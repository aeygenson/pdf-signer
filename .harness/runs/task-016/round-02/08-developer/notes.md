# Task 016 · Round 2 · Developer

## Reviewed

- Read the approved task design, Python guidelines, earlier round handoffs, the latest human decision, and the affected implementation and regression tests.
- The prior attempt's recorded pre-fix run reproduced the oversized test IDs and NULL-revision crash. The Windows permission finding came from inspecting the original create-then-restrict sequence.

## Changes

- Applied the saved round 2 patch with `git apply` to all 11 files listed in the handoff.
- Short explicit IDs keep large fixture inputs out of CI logs. The collection gate enforces a 200-character limit.
- Windows export supplies a protected owner-only DACL in the initial exclusive `CreateFileW` call. Private creation failure propagates as an export failure. The existing known FAT/exFAT fallback applies.
- Library startup validates both the database schema and revision. A NULL revision enters the localized corrupt-library state and the regression checks that the database bytes are preserved.
- No test was disabled by the patch. Two Windows integration tests skip on Linux. The added suppressions are `PLC0415` (PY-IMP-5, Windows-only ctypes access) and `S603` (PY-SEC-2, fixed pytest collection command).

## Verification

- `git diff --check` passed. Pytest collection in the main venv measured a longest node ID of 166 characters.
- Main-venv NULL/malformed-revision and export-permission tests passed with 11 passed and 2 Windows-only skips.
- The standalone gate, `python -m pytest -q -ra tests/test_code_quality.py`, passed all 6 cases, covering Ruff lint and format, mypy for the three platforms, and the node-ID limit.
- The full main-venv Linux run from the task worktree, `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra`, finished with 854 passed and 19 skipped in 198.92 seconds. Skips were platform-specific, desktop opt-in, or due to the unavailable native network isolation probe.
- Main-venv `python -m pip wheel --no-build-isolation --no-deps .` built the Linux wheel. The Linux PyInstaller build with the pinned freezer and hooks verified its resources, launched twice, and both launches saw a healthy SQLite library.
- The initial suite and frozen build hit disk exhaustion under `/tmp`. That suite reported 42 failures, 793 passes, 19 skips and 19 errors. The suite was restarted with a temporary directory on the worktree filesystem and the frozen build passed there.

## Follow-up

- Verify private Windows creation and failure handling in Windows CI. The orchestrator owns CI and Package on Linux, Windows x64 and macOS arm64, including built installer smoke and the light/dark library screenshots.
