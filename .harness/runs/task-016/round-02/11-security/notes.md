# Task 016, round 2 security review

**Verdict: rejected. Next role: developer.**

The export destination guard compares resolved path spellings at `pdf_signer/library/storage.py:146`. CPython's POSIX resolver preserves the submitted spelling of ordinary path components. On a case-insensitive APFS volume, a case variant of the active database path can therefore pass the guard and let the export replace SQLite with JSON. A case variant of the legacy backup directory can also bypass the descendant check. This is a new export-path issue, separate from the earlier concurrent publication and Windows staging ACL issues. Reject destinations by filesystem identity for protected files and their directory ancestors, and test that the original bytes survive on a case-insensitive volume. The finding follows from source review. macOS runtime verification is pending. [Apple APFS FAQ](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/APFS_Guide/FAQ/FAQ.html)

The Windows export design paragraph still describes applying an ACL after creating an empty file. The implementation now supplies a protected owner-only DACL to the initial exclusive `CreateFileW` call, and fails closed on ACL-capable volumes if private creation fails. Update the paragraph to match.

## Read and checked

- Reviewed the project diff from `d39b97f`, design sections 3 and 5, task design and risks, data paths, Python guidelines, and prior security handoffs. Checked migration publication and backup recovery, SQLite access and rollback, bundle parsing and merge, export permissions, and picker wiring.
- The saved developer patch is already present in tracked HEAD. `git apply --reverse --check .harness/runs/task-016/failures/round-02-developer-2.patch` passed. The NULL-revision test exercises a structurally valid SQLite file with an incompatible schema and verifies the corruption state and original bytes. The revision reader independently rejects NULL and malformed values.
- Import reads the selected regular file with a bound, validates the records and PNGs, and uses parameterized SQL. Bundle fields supply no paths or commands. No credential additions or dependency, pin, or packaging changes surfaced in the task diff. pip-audit was unavailable in the main venv and on PATH.
- Reviewed the flagged skips and suppressions. Skips cover platform-specific semantics or absent hard-link support. The narrow suppressions cover platform-only imports, fixed subprocess invocations with separate arguments and bounded waits, forwarding test wrappers, the approved exception name, and a shared import-error mapping. The existing atomic replacement suppression preserves the project's tested commit boundary.

## Ran on Linux

- Main venv with `QT_QPA_PLATFORM=offscreen`, from the task worktree. `python -m pytest -q` returned 854 passed and 19 skipped in 154.67 s.
- `python -m pytest --collect-only -q` collected 873 node IDs. The longest was 166 characters.
- `python -m pytest -q -ra tests/test_code_quality.py tests/test_icons.py::test_wheel_contains_bundled_icons` returned 7 passed. This includes the Ruff and mypy gate and a local wheel build.
- `git diff --check d39b97f -- . ':!.harness'` passed.

Only the two inbox artifacts were created. Windows DACL execution, macOS filesystem verification, installed-app smoke tests, hosted CI and Package, and CI screenshots remain pending. The Package workflow targets Windows and macOS, and PyInstaller was unavailable in the main Linux venv.
