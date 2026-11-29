# Task 010, round 4 developer notes

## Reviewed

- Read the task design and scope decision, the cross-platform architecture and Python guidelines, and the earlier handoffs. Checked those reports against the platform paths, process runner, Word guard, converter, UI and tests in the checkout.
- Reviewed the inherited test marks. The POSIX owner, account, FIFO and signal tests rely on APIs or semantics unavailable on Windows. The desktop mark requires opt-in to a native Qt session. The LibreOffice mark is conditional on installation. This round adds no skips and changes no gate settings.

## Changes

- Added `core/convert_types.py` and `core/office/libreoffice.py`. Moved LibreOffice's profile and argv handling out of `core/convert.py` and retained the Linux launcher precedence. Discovery checks the platform's installed LibreOffice candidates. Conversion tries compatible backends in order, shares a single timeout budget, clears partial output before fallback and retries workspace cleanup. Existing callers can still pass a LibreOffice launcher as `converter`.
- Updated `core/converter_find.py`, `ui/convert_actions.py` and both translation tables with suffix-aware discovery and localized installation hints.
- Changed `core/share/runner.py` and `core/share/process_windows.py`. Previously, a launcher could exit and leave a child before job assignment. The runner now creates the helper suspended, assigns it to a kill-on-close job and only then resumes it. The regression test covers refused assignment and a successfully contained fast exit.
- Changed `core/office/word_guard.py`. Previously, `ZipFile` allocated entries before the count check. The guard now validates the central-directory size and walks the actual entry headers before creating `ZipFile`. Regression cases cover oversized count, a forged count, and an oversized directory.
- Updated `docs/run-from-source.md` to describe CI and screenshots as planned and label deferred live checks that depend on future features.
- Updated tests for the moved APIs and added coverage for per-OS discovery, converter fallback, total timeout and localized UI hints. The new `N818` suppression on `ConverterUnavailable` records the design's required class name (PY-NAME-3). The cancellation exception's existing suppression moved with its definition.

## Design conflicts settled

- `docs/design/task-010.md` section B allowed a gap before Windows job assignment and a `taskkill` fallback. The later scope decision requires containment before any helper code runs. Failure to contain therefore kills the still-suspended root and reports launch failure.
- The scope note at `docs/design/task-010.md:526` mandates ZIP bounds but leaves the format and size details open. The guard limits directory bytes to 2 MiB and refuses ZIP64 directory records and ambiguous directory layouts, where the standard ZIP reader could use different metadata. Such a package is marked unsafe for Word.

## Verification

- Reproduced the Windows fake fast-exit failure and the Word guard's premature `ZipFile` construction before applying the fixes. The first per-OS discovery tests also failed before the new API was implemented.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra` on Linux with Python 3.14.4 passed 485 tests in 113.09 seconds. Two existing tests skipped because the native network namespace probe failed. Real LibreOffice tests executed, and the suite passed mypy checks targeting Linux, Windows and macOS.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy pdf_signer tests` and `git diff --check` passed.
- `python -m pip wheel --no-deps --no-build-isolation --wheel-dir /tmp/pdf-signer-task010-wheel .` built the wheel successfully.

## Deferred checks

- Native Windows job and LibreOffice execution, native macOS LibreOffice execution, and desktop screenshots require the later runner or live checks. The current Linux suite exercises native Linux process groups and LibreOffice plus substituted Windows and macOS discovery and Windows job ordering.
- Tester focus is the job assignment and resume order, bounds on actual ZIP metadata, and the isolation of partial output between converter attempts.

## Noticed, not touched

- `docs/design/task-010.md:262` records planned Word automation whose security setting may need restoration after cancellation. The user moved this finding to the Word/Pages task.
- `pdf_signer/core/convert_archive.py:59` opens a ZIP to identify Writer's format before reading bounded manifest members. It has no central-directory bound of its own. The requested limit applies to the Word link-risk guard.
