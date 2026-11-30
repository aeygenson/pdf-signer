# Task 011 round 4 developer

## Read

- Read the approved Open with and CI design, architecture and Python guidelines, the earlier developer, architect, tester, security and human handoffs, and the current file-open, save and PDF-open paths. The two round 3 security findings are new to this round of review.
- Checked the existing workflow, LibreOffice ZIP bounds and Windows runner docstring in source. The ZIP preflight uses the shared bounding helper, and the runner docstring describes suspended launch and job assignment.

## Changed

- `pdf_signer/ui/open_events.py`, `pdf_signer/ui/save_actions.py` and `pdf_signer/ui/main_window.py` serialize OS file-open requests and defer delivery while save, save-as, open or close is on the UI stack. Qt can process timers inside a dialog and while returning from it, after the modal widget disappears. The guard stays active through the operation and unwinds on every exit. Once a conversion is running, supported requests still reach the existing busy check. The regression in `tests/test_open_events.py` uses a real overwrite dialog and verifies the original PDF's page count after saving.
- `pdf_signer/core/document.py` checks size and regular-file status on the open Windows source handle, reads at most the observed size plus one byte, checks that the length agrees, and closes the source before handing the bytes to MuPDF. Two translated errors in `pdf_signer/strings/en.py` and `ru.py` cover oversized input and allocation failure. `tests/test_document.py` exercises the Windows branch at the size limit and one byte beyond it.
- No new skips or suppressions. The existing Qt override exemption preserves its required name. The fixed-argument subprocess exemptions cover the screenshot launch, OS process probes and junction fixture. The screenshot script's late imports follow home isolation. The offscreen capture branch and its Linux test exercise the capture script without a native session, while the native workflow uses the platform-specific capture.

## Ran

- Ran both new regressions before fixing the source. Both failed. The incoming PDF became active during overwrite confirmation, and the Windows path accepted the oversized input.
- The first modal-only guard passed the focused tests but failed the full suite. The dialog dismissed before the save resumed and the saved original had one page instead of two. Replaced the guard with operation tracking.
- After the final fixes, `python -m pytest -q tests/test_document.py tests/test_open_events.py tests/test_i18n.py` passed all 15 cases.
- `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` finished with 531 passed and 10 skipped in 132.14 seconds. This included real LibreOffice conversion, offscreen capture, Tests 9 and 10, the ZIP tests and the quality gate. Eight skips required a native OS or desktop, and two required Linux network namespace support.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy pdf_signer tests` and `git diff --check` passed. `python -m pip wheel --no-deps --no-build-isolation --wheel-dir /tmp/task011-round4-wheel .` built the wheel.

## Design conflicts settled

- `docs/design/task-011.md:50` schedules delivery on the GUI event loop. The design does not cover reentry during nested event loops. Deferring until the operation ends preserves the save target and keeps file-open requests in arrival order. The conversion busy check continues to apply.
- `docs/design/task-010.md` does not specify a Windows PDF read limit. The 128 MiB ceiling bounds the round 3 in-memory source snapshot. Oversized files receive a translated error before their contents are read.

## Pending verification

- The orchestrator's four-runner GitHub rerun and Windows and macOS native screenshot artifacts are pending. Review the Windows encrypted overwrite in particular. Linux exercises the Windows implementation branch, while native CI exercises Windows handle semantics.
- The user's quick Linux live check of PDF, DOCX and shortcuts remains pending. The deferred live checks are documented in `docs/run-from-source.md`.

## Noticed, not touched

No additional out-of-scope issues identified in the paths reviewed.
