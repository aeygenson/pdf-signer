# Task 13 developer notes

## Read

- The round 1 user decision and architect handoff, task-010 Step 5 and its sharing and CI sections, task-013, design §§3.9 and 8a, architecture, and the Python guidelines.
- Existing share backends, process runner, saved-file validation, Qt sharing and clipboard code, CI workflow, and screenshot and share tests. Checked the ABI against [Microsoft's MAPISendMailW documentation](https://learn.microsoft.com/en-us/windows/win32/api/mapi/nc-mapi-mapisendmailw) and [MapiMessageW layout](https://learn.microsoft.com/en-us/windows/win32/api/mapi/ns-mapi-mapimessagew).

## Changed

- Wired platform selection through `core/share/backends.py` and `host_env.py`. Added Windows discovery, MAPI compose, Telegram and WhatsApp desktop, WhatsApp Web and Evernote Web, and Explorer reveal in `core/share/windows*.py`. Added English and Russian strings. Copy file uses the existing Qt file URL clipboard code.
- Added fake-host and native Windows tests in `tests/test_share_windows*.py`. The Windows desktop test reads `CF_HDROP` after the actual `Sharing._done` call. Added light and dark Share captures on Windows and Linux offscreen. The Windows capture asserts Show in folder and Copy file.
- Updated the architecture file table and the CI coverage description in `docs/run-from-source.md`. The approved Windows live-check steps were already present.
- Added one Ruff suppression in `pdf_signer/core/share/host_env.py:39` for S606 under PY-SEC-2. Windows ShellExecute opens only the three fixed share URLs.

## Design conflicts settled

- `docs/design/task-013.md:30` and the failure table treat native MAPI result 1 as user cancellation. The shorthand at line 73 could be read as mapping native result 1 to helper exit 1. Used exit 0 for cancellation and exit 1 for native failure, with all three cases tested.
- `docs/design/task-010.md:299` names the WhatsApp protocol key. `docs/design/task-013.md:31` checks for a nonempty default command under that key. Used the narrower check so a key without an open command does not advertise the app.
- `docs/design/task-013.md:30–32` requires absolute launch paths but does not give an outcome for malformed roots or a relative Telegram registry entry. Relative executable paths are rejected, and a relative DLL root reports helper exit 3. This avoids executable lookup in the working directory. There are tests for the MAPI root and Telegram cases.

## Verification

- `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra --durations=5 -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` passed with 650 passed and 15 skipped. This includes the five gate checks and the ten-image offscreen screenshot check. The skips were native platform or desktop requirements and two Linux network namespace cases.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, and `mypy pdf_signer tests` passed. The full suite also passed the mypy Linux, Windows, and macOS views. Initial gate failures involved the Windows call annotation, unused choice, environment name, and assertion formatting. These were corrected before the final run.
- `python -m pip wheel --no-deps --no-build-isolation --wheel-dir <temporary directory> .` built `pdf_signer-0.1.0-py3-none-any.whl`. `git diff --check` passed.

## Open checks

- The orchestrator runs GitHub CI on Linux, Windows, and macOS arm. Pay particular attention to the Windows isolated MAPI export, the native clipboard file list and Share captures. CI can establish that Explorer starts with the selection argv. Explorer's actual selection, attachment compose in Outlook or Thunderbird, client-free fallback, Telegram and WhatsApp behavior, and pasting into actual apps remain in the Windows live checklist.
- The approved residual risks still apply. Editing or removing the saved file before the client reads it can change what the client sees. The Explorer selection syntax needs the live check. The Windows system Share dialog is deferred under Q5.

## Noticed, not touched

- No additional out-of-scope defects recorded.
