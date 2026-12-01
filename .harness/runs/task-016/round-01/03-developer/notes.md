# Task 016 developer round 1

## Read

- Approved task design, human handoff and approval notes, design sections 3.4 and 5, architecture data paths, and Python guidelines.
- Existing library store, validation and permissions helpers, library UI, screenshot tooling, installer scripts, and test sources.

## Changed

- Added private SQLite storage with version and integrity checks, rollback-journal transactions, and revision checks. Added verified legacy migration, read-only recovery, and resumable backups.
- Added bounded JSON bundles with PNG validation, atomic export, and additive import under one transaction. The import reuses existing people by role or case-insensitive name and skips signatures with identical image bytes in the same person and kind.
- Added both transfer controls and translated notices in Manage signatures. Updated Linux uninstall, screenshot capture, storage documentation, and tests. The handoff lists the paths.

## Verification

- `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra` from this worktree with the main venv passed with **780 passed, 17 skipped**. The skips cover native Windows/macOS APIs, the opt-in desktop probe, and two unavailable Linux network-isolation probes. The suite includes the three-platform mypy gate, wheel-content build, concurrency, migration recovery, malicious bundle input, and Qt transfer tests.
- `ruff check pdf_signer tests packaging`, `ruff format --check pdf_signer tests packaging`, `mypy pdf_signer tests`, `bash -n uninstall.sh`, and `git diff --check` passed.
- `python -m pip --no-cache-dir wheel . --no-deps --no-build-isolation` built a wheel in a scratch copy. An isolated installation of the wheel opened offscreen and created a usable SQLite library.
- `PYTHONPATH=. python tests/ci_screenshots.py --out /tmp/task016-shots.2iOtzR --expect-platform offscreen` captured all 12 screenshots. Visually checked `library-light.png` and `library-dark.png`.
- During testing, injected SQLite exceptions exposed that Python-created errors can lack `sqlite_errorcode`. The adapter now handles missing error codes and the rollback tests pass. The Windows mypy view also caught an untyped kernel return value. It is now converted explicitly.
- Hosted CI and native Package smoke tests remain pending the orchestrator's push. The existing Package matrix covers Windows and macOS ARM. Linux uses CI and the wheel/installer checks. Native installed-app migration and cross-machine transfer remain to be checked on those hosts.

## Design conflicts settled

- `docs/design/task-016.md:61` and `docs/design/task-016.md:85` combine cascading deletion with a guarantee that dropped rows survive. A person deletion is refused if it would cascade into an unreadable row. The transaction test verifies preservation.
- `docs/design/task-016.md:165` leaves the chosen export path unrestricted. An export targeting app-managed library or backup paths is refused to preserve the live data and recovery copy. This has a regression test.
- `docs/design/task-016.md:85` and `docs/design/task-016.md:165` leave unreadable records outside the exported shape. Export refuses a snapshot containing dropped records, so it cannot report success with an incomplete bundle.
- `docs/design/task-016.md:194` leaves unpaired Unicode surrogates unspecified. A supplied timestamp that SQLite cannot encode is rejected as an invalid bundle. The corresponding legacy record is counted as invalid and retained in the old index backup.
- `docs/design/task-016.md:190` maps built-in roles to existing people, while the transfer describes the whole library. Import preserves a destination built-in person's existing name as required by additive import.
- A kill during backup destination reservation can leave an empty hidden `.pending` file. A retried move uses the next available name and preserves all original file contents. Review this alongside the documented hard-link fallback and two-window race.

## Suppressions

- PY-NAME-3 preserves the design's `DbProblem` spelling. PY-IMP-5 gates the Windows kernel import. PY-ERR-8 maps both regular-file checks to the same invalid-bundle error. PY-SEC-2 and PY-TYPE-4 cover fixed test subprocess commands and typed fault-injection wrappers.

## Noticed, not touched

- `.github/workflows/package.yml:26` defines Windows and macOS ARM jobs. Linux runs in `ci.yml`.
