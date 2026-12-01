# Task 016 · Round 3 · Developer

## Reviewed

- Read the approved task design, library requirements and architecture paths, Python guidelines, earlier handoffs, saved patch, export guard, and its caller and tests.
- The export guard compared path spellings. A case alias can refer to the active database or to a destination inside the legacy backup folder.

## Changed

- Applied the saved round 3 patch with `git apply`. `pdf_signer/library/storage.py` compares the filesystem identity of the destination and its ancestors against protected entries, in addition to the existing path check.
- `tests/test_library_export_permissions.py` exercises a database alias and a destination under a backup-folder alias through `Library.export_to`. On case-sensitive Linux it models the filesystem's stat results. Both cases verify that protected bytes are preserved.
- Added no skips or suppressions. Existing Windows ACL integration tests are platform-gated. Earlier library skips cover POSIX permissions, links and FIFOs, or depend on hard-link support. The reviewed earlier suppressions concern platform-specific imports, fixed subprocess arguments, the designed exception name, or deliberate test and error-handling boundaries.

## Ran

- From the task worktree with the main venv, `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_library_export_permissions.py -k case_alias` reproduced both failures before the storage change and passed both afterward.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q` reported 856 passed and 19 skipped in 163.28 seconds.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra tests/test_code_quality.py` reported 6 passed, covering Ruff lint and format, mypy for the three platform views, and the collected test ID limit.
- `python -m pip wheel --no-deps --no-build-isolation --no-index .` built the wheel. A Linux PyInstaller build using the pinned freezer and hooks passed resource validation and two startup checks against the same SQLite library.
- `git diff --check` and reverse patch applicability passed.

## Open verification

- Native case-insensitive filesystem coverage, the CI and Package matrices, built installer smoke tests, and light/dark CI screenshots remain with the orchestrator. Review the backup-directory alias test as well as the active-database case.

## Noticed, not touched

- `docs/design/task-016.md:169` and its test notes still describe a post-creation ACL adjustment with icacls. The implementation supplies a protected owner-only DACL during exclusive creation and fails closed on ACL-capable volumes. This documentation follow-up belongs to the architect.
