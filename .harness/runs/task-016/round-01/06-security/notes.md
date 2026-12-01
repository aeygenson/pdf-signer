# Security review · task 016 · round 1

**Verdict: rejected, next role architect.** The task design explicitly permits the publication fallback and relies on the Windows home directory to protect exports. Both assumptions need revision. Round 1 contains no previous security rejection.

## Findings

- **Critical · `pdf_signer/library/migrate.py:92` · PY-ERR-7.** On the fallback path, a second startup can overwrite a database after the first process has published and committed changes. The interval between checking and replacing can span an arbitrary scheduler pause. A Linux fault-injection check in a temporary directory confirmed a committed record disappeared and the database went from revision 2 to revision 1. The legacy backup has no copy of that commit. Require atomic no-clobber publication and preserve the legacy fallback if safe publication is unavailable.
- **High · `pdf_signer/library/transfer_io.py:32` · PY-PRJ-4.** The Windows save picker can target any writable directory. The export temporary file is created there and the writer skips applying private file permissions on Windows (`pdf_signer/core/fsutil.py:164`, `:174`). On an ACL-capable filesystem, another local account with inheritable read access to the destination directory can read the complete signature export, including while it is being written. This follows from the source and Windows file creation semantics. Native verification remains open. Apply private permissions at creation and preserve them when publishing. [Microsoft file security documentation](https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights) · [CPython 3.14 Windows file-open implementation](https://raw.githubusercontent.com/python/cpython/3.14/Modules/posixmodule.c)
- **Medium · `pdf_signer/library/migrate.py:128` · PY-ERR-7.** A process stop after claiming a backup slot can leave a permanent reservation. Restoring that on-disk state in a temporary directory and rerunning produced `.library.json.pending` and `library.json.1`. Test the stop inside the helper, preserve active reservations, and recover abandoned ones. The current hard-kill tests stop after the helper returns and exclude pending files when comparing the final trees.

## Reviewed

- Read the task diff against `d39b97f`, design requirements, the current storage and transfer code, the filesystem helpers, PNG validation, and the migration, concurrency, transfer and UI tests. Reviewed the captured cases directly against source.
- Traced legacy and import input through bounded reads, metadata and PNG validation, and SQLite bindings. Imported references stay in memory as keys. Legacy image paths require validated IDs. SQLite query values use bound parameters. Reviewed transaction rollback, database and journal permissions, link checks, export replacement, backup state, and the design's risks. No new credentials, secret-bearing logs, dependency changes, or lockfile changes were identified.
- Reviewed every flagged skip and suppression. Mode, link and FIFO checks are conditional on platform or filesystem support. The Windows-only import, exception name and two TRY301 pragmas have local rule IDs and limited scope. Subprocess test suppressions cover fixed probe code with separate arguments and bounded waits or a timeout. The argument-type suppressions are test-only forwarding wrappers. The FIFO suppression handles the Windows typing view.

## Verification

- `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra` using the project development environment and a temporary pytest cache. **825 passed, 17 skipped** in 153.73 s, including the five quality-gate checks. Skips covered native Windows/macOS, opt-in real desktop and unavailable Linux network isolation.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, and `mypy pdf_signer tests` passed independently. Ruff formatting and mypy covered 251 source files. `git diff d39b97f --check` passed.
- Built a Linux PyInstaller onedir bundle in a temporary directory with the shared freezer arguments and the packaging launcher. PyInstaller 6.22.3 completed successfully. The frozen app stayed alive for the five-second offscreen smoke run with an isolated profile and created a SQLite library with two default people and `quick_check = ok`.
- Ran two isolated checks for the publication interleaving and abandoned reservation, with the results above.
- Native installer smoke tests, hosted CI/Package results and CI screenshots were outside this local review and remain unverified. The Package workflow currently has Windows and macOS-arm jobs. `pip-audit` is unavailable in the review environment.

Only these two requested harness reports were written in the workspace. No project source or test files were edited.
