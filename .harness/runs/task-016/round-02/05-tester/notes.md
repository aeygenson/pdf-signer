# Tester, task-016 round 2

**Verdict: approved.** I did not find a defect in the round 2 fixes.

## Read
- Round 2 code: `core/directory_lock.py`, `library/migrate.py` (publication, backup markers) and the developer notes.
- Round 1 security findings.
- The new tests `test_library_publish.py` and `test_library_export_permissions.py`.
- I did not re-read `core/windows_export.py` and `storage.py` in depth.

## Ran
- Full suite on Linux: `QT_QPA_PLATFORM=offscreen pytest -q`. Result: 833 passed, 19 skipped. This includes the quality gate (ruff, format, mypy).
- New file `tests/test_library_publish_adversarial.py`: 9 passed. Ruff, format and mypy are clean on it.
  - Fresh backup markers with hostile content (own PID, text, 40 digits, "-5", "1e3") never lose the legacy file.
  - A marker held by a live owner is kept, and the legacy file goes to slot `.1`.
  - An existing backup is never overwritten.
  - A dangling symlink at the database path is not replaced.
  - Publishing is a no-op when the database already exists.
- Turned one condition around (the backup slot-collision check forced to `True`) in a temporary copy: 7 of the 9 tests failed, so the tests can fail. The copy is deleted.

## Skips and suppressions
- Every flagged skip is platform-conditional: POSIX modes, links, FIFOs, native Windows ACL and volume checks.
- Suppressions carry a rule ID and a reason.

## Not tested
- The Windows ACL and named-mutex paths (no Windows here).
- Hosted CI and Package results, and the screenshots.
- The two-process Windows lock.
