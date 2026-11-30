# Task 016 developer round 2

## Read

- Read the approved round 2 design and human handoff, earlier role handoffs and security findings, design section 5, architecture storage paths, and Python guidelines.
- Inspected the publication and backup paths, the atomic writer and transfer entry point, and the migration, concurrency, permission, hostile-import, and UI tests.

## Changes

- Fallback publication previously checked the target before replacing it without holding a lock. Publication now serializes both paths and takes the exclusive PID marker before rechecking and replacing. A live owner causes a bounded wait. On timeout the app keeps the old library readable or shows the localized retry message for an empty library.
- Windows exports previously inherited the selected folder's DACL. The writer now secures the empty staging file before writing, checks its identity, and opens it exclusively for the write. An ACL setup failure preserves the old export. A confirmed FAT/exFAT volume uses the existing warning.
- Backup reservations previously had no owner or scavenger. PID and age checks now recover abandoned slots under the directory lock. Recovery also covers a crash after rename but before marker removal.

## Verification

- Reproduced the lost commit for creation and migration, busy-lock bypass, abandoned backup marker for dead and aged owners, and absent export permission check against the prior code.
- `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -ra` from the task worktree passed with **833 passed, 19 skipped** in 147.32 s. Skips cover native Windows/macOS APIs, the two new Windows ACL tests, the opt-in desktop probe, and two unavailable Linux network-isolation probes.
- The focused regression and quality gate run passed with **13 passed, 2 skipped**. Standalone Ruff lint, Ruff format check, and mypy also passed. The full suite includes the Linux, Windows, and macOS mypy views.
- A Linux wheel built with `pip --no-cache-dir wheel . --no-deps --no-build-isolation`. An isolated target installation opened two SQLite libraries and passed an export/import smoke test.
- The offscreen screenshot script generated 12 images. Both Manage signatures captures show Export and Import in the bottom row.
- `bash -n uninstall.sh` and `git diff --check` passed.

## Design conflicts settled

- The steps in `docs/design/task-016.md:145` and `:153` leave interrupted PID initialization unspecified. An empty publication or backup marker found under the same directory lock is abandoned because any writer still initializing it would hold that lock. The existing one-hour backup expiry also handles older reservation files.
- If Windows cannot identify a volume or its ACL capability, export fails before writing. Only a confirmed FAT-family volume without persistent ACLs qualifies for the approved exception in `docs/design/task-016.md:170`.

## Suppressions and native checks

- New PY-IMP-5 suppressions cover platform-only locking and handle APIs. New PY-SEC-2 suppressions cover fixed OS tools and the subprocess crash probe with separate arguments. The two new Windows skips require actual DACL and volume behavior.
- Reviewed the flagged earlier skips and suppressions. The skips cover POSIX modes, links or FIFOs and the hard-link-specific recovery probe. The suppressions cover the approved exception name, platform-only imports, import error mapping, and typed fault wrappers or fixed subprocesses. Existing checks were retained.
- Hosted CI, Package, native Windows ACL and PyInstaller smoke results, and hosted screenshot artifacts remain pending the orchestrator's push. The current Package matrix covers Windows and macOS ARM. Linux uses the CI and wheel checks.

## Tester focus

- Check that an export into a Windows folder with inherited read access has a private DACL after replacement and that a failed `icacls` leaves the previous export intact.
- Check that a contender preserves committed revisions and that a process exit between backup reservation and rename leaves the original data recoverable under its original filename.

## Noticed, not touched

- `.github/workflows/package.yml:26` has Windows and macOS ARM jobs. Linux verification runs in CI.
