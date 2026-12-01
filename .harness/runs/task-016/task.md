PDF Signer, task 16 (plan item 11): the signature library in one SQLite database, automatic migration of the old library, export and import.

Why: the user decided (docs/design.md section 5, "Позже ... отдельная задача после Windows и macOS") to keep the whole library in one file `library.sqlite3` instead of `library.json` plus `signatures/*.png`. Items 1-10 are merged (tasks 1-15: Linux, Windows x64, macOS Apple Silicon, installers, CI on three systems with a Package workflow).

Source of truth: docs/design.md section 5 (the paragraph starting «Позже (решение пользователя...»: SQLite from the Python standard library, no new dependencies; same permissions and folder checks; every change is one transaction; images validated on write and read; on first start the old library migrates by itself, each image compared; old files are NOT deleted but moved/renamed into a backup folder; if migration fails, keep working with the old files and show a clear message; a corrupt database does not crash the app and never silently shows an empty list; export and import of the whole library as one file in «Управление подписями»; the library interface for the rest of the app does not change), section 3 for the library UI, docs/architecture.md (data paths per OS from task 10), docs/python-guidelines.md.

## Defaults chosen by the orchestrator (the architect may refine; flag a real trade-off as needs_human)
- Export: one file the user chooses where to save, containing the whole library (people, signatures, initials, typed-signature settings, images), with a format/version marker. No password (the user decided: the library has no password; protection is file permissions). The export file is written with owner-only permissions where the OS supports it and atomically; the UI warns that the file contains signature images and should be kept like scanned documents.
- Import: adds to the current library and never deletes or overwrites existing entries; exact duplicates are skipped; name clashes are kept as separate entries (or renamed, architect decides); the whole import is one transaction (all or nothing); the file is fully validated first (size limits, version, image checks, no paths taken from the file); a summary is shown ("added N, skipped M").
- Migration and the backup folder must be safe to repeat after a crash at any point (idempotent), and must not lose the old library in any outcome.
- Concurrency: two app windows/processes at once must not corrupt the database (SQLite locking, busy timeout, short transactions).

## Orchestrator constraints
- The architect writes a short task design (docs/design/task-016.md, <= 300 lines) mapping section 5 to files and tests; the orchestrator approves it, or asks the user if it needs a product decision or a dependency.
- ONE developer round for all the work; remaining rounds are for fixes from real CI, which the orchestrator runs by pushing the task branch (CI and Package workflows on linux, windows, macos-arm).
- Paths only from the app's data-path functions; nothing read from the import file is used as a path.

## Rules
- No other behaviour change. Files <= 300 lines, strings ru and en, gate clean. No new dependencies.
- The installed (PyInstaller) app must keep working: the smoke tests of the built app stay green.
- User rule: whiteout is a visual cover, not redaction. Rare races caused by the user's own action in a split second are documented as residual risks.

## Acceptance
- Tests: migration (normal, partial/crash at each step and rerun, corrupt JSON, missing or bad PNG, already migrated), corrupt or locked database, permissions, transactions, export/import round trip, hostile import files (wrong version, huge, bad images, duplicate IDs), two processes at once; UI tests for export/import in «Управление подписями».
- Full suite and gate green locally on Linux; CI and Package green on linux, windows and macos-arm.
- Screenshots: «Управление подписями» with the export/import buttons (light and dark) from CI.

## Correction from the orchestrator (2026-12-01, replaces the earlier correction)
The current round is 3. Write round 3 in the handoff (the earlier correction about round 2 is obsolete; round 2 is finished).
Round 3 has one fix, from security's round 2 rejection: export must not replace the active database (or the legacy backup folder) through a filesystem alias such as a different letter case on a case-insensitive filesystem.
The developer already did this fix in two attempts that were refused only because the handoff said round 2. The complete work is saved in `.harness/runs/task-016/failures/round-03-developer-2.patch` (pdf_signer/library/storage.py and tests/test_library_export_permissions.py): apply it with `git apply`, check it, run the full suite from the task worktree with the main venv, and hand off for round 3 to the architect.
