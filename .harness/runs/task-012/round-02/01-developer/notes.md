# Task 012, developer round 2

## Read

Task 010 Step 4 and the accepted decisions, the task 012 mapping, design §3.8 and §8а, architecture §11, Python guidelines, round 1 handoffs, and the converter, runner and regression sources. Round 1 was the first security rejection.

## Changed

- `word_macos.py` and `test_office_mac_cleanup.py` hold a shared lock in the Office container across probe, conversion and cleanup. A competing lock now causes unavailable before the probe. Previously the process-local lock admitted another PDF Signer process to the same Word automation-security setting.
- `convert.py` and `test_office_boundary.py` recognize a ZIP footer on the open source descriptor before copying. An oversized prefixed Writer ZIP named `.doc` now fails without creating a private copy. Directory validation still runs on the private copy for admitted input.
- `word_windows.py`, `word_windows_script.py`, `word_windows_process.py`, `test_office_scripts.py` and `test_office_windows_process.py` require the recorded PID and creation time. Cleanup verifies the creation time and checks liveness through a Windows handle, then holds the handle while the unchanged `taskkill /PID n /T /F` runs. Windows reserves the process ID while the handle is open. A replacement, an exited process, or an unverifiable identity skips cleanup. [Microsoft on process ID lifetime](https://devblogs.microsoft.com/oldnewthing/20110107-00/?p=11803%2F)

## Ran

- Before fixes, the prefixed ZIP and lock contention cases each failed in a focused pytest run. The Windows PID record cases failed six assertions across Cancel, timeout and error. The final focused run, `python -m pytest -q tests/test_office_boundary.py tests/test_office_scripts.py tests/test_office_mac_cleanup.py tests/test_office_windows_process.py`, passed all 70 cases.
- `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` passed with 615 passed and 10 skipped. This includes real LibreOffice `.docx` conversion and the gate for Linux, Windows and macOS mypy targets. Two skips were network namespace checks and eight require a desktop or another OS.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy pdf_signer tests`, `python -m pip wheel --no-build-isolation --no-deps --wheel-dir /tmp/pdf-task012-r2-wheel .` and `git diff --check` passed.
- A source check confirmed Pages can quit by name after a stopped snapshot. No macOS or Windows live automation was run. GitHub CI is the orchestrator's check.

## Open decision

1. Approve a macOS design that binds operations to a process instance and establishes launch ownership. I recommend that the architect evaluate instance-addressed Apple events for Word and Pages, with fallback when identity cannot be established and quit only with positive ownership. The approved `osascript` scripts address apps by name. An identity probe immediately before sending a name-addressed command would still race with app replacement. This affects both the Word restore and the Word/Pages quit paths in `mac_cleanup.py`, plus the Pages script's own quit. The shared lock fixes the interleaving between PDF Signer conversions. It does not lock a user's app launches or restarts. [Apple process-addressed Apple event API](https://developer.apple.com/documentation/foundation/nsappleeventdescriptor)

Tester focus is lock contention before the Word probe, verifying Windows handle lifetime through the helper, and oversized prefixed archives. The macOS app-identity case remains open and the task needs a design decision before approval.

## Noticed, not touched

None.
