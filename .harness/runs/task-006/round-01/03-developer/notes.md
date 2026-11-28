# Developer notes

## Read

- Read design §3.9, both task designs, the Python guidelines, and the human approval. Verified the Windows/macOS note was already present in task-005.
- Checked the Linux backend, share service, Qt menu and clipboard flow, and their tests. The fixed Evernote URL redirected to Evernote's account sign-in endpoint.

## Changed

- Added Evernote next to WhatsApp in the Linux backend and added the English and Russian menu text and hint.
- Shared the browser launch, reveal, and clipboard request in `linux_files.py`. The existing service handles availability and saved-file identity, and the Qt handler performs the clipboard copy and displays the hint.
- Extended the WhatsApp command test to cover both targets and added a Qt test for Evernote's tooltip, clipboard file, and status hint after a failed reveal. During testing, corrected the assertions to account for mail discovery probes and the existing tooltip presentation.

## Design conflicts settled

- `docs/design/task-006.md:53` describes a launch failure if the opener disappears before the click. `docs/design/task-005.md:101` requires refreshing availability before dispatch. Kept the earlier check so a missing opener yields `share.error.unavailable` without dispatch. A launch failure after discovery yields `share.error.failed`. The Linux test covers both cases.

## Verification

- `python -m pip wheel --no-build-isolation --no-deps --no-cache-dir --wheel-dir <temp-dir> .` built the wheel successfully.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q` passed all 285 tests.
- `python -m ruff check pdf_signer tests`, `python -m ruff format --check pdf_signer tests`, and `python -m mypy pdf_signer tests` passed across 131 Python files. `git diff --check` passed.

## Open live check

- The user's KDE/Wayland check remains pending. Use Share → Evernote (web) and verify the browser opens Evernote, Dolphin selects the saved PDF, and the file can be pasted or dropped into a note. The automated tests use a fake desktop and offscreen Qt.
