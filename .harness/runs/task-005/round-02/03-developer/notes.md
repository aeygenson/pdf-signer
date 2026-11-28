# Task 005, round 2 developer

Approved for architect review. This step records the user's decision and makes no code changes.

## Read

Reviewed the task design, design §§3.9, 5, 8a and 10, architecture §11, Python guidelines, earlier handoffs, and the current file identity, Share UI, mail routing, and test code.

## Changed

- Added the accepted risk under Risks in `docs/design/task-005.md`.
- Recorded the security decision below for the next reviewer.

## Security notes

The user accepted that a delayed mail, Telegram, or KDE Connect consumer can reopen the original saved path after the final identity check. The decision assumes the user's own folder, where a process with the user's privileges can already replace the file. A snapshot would offer no protection against that process and could interfere with Snap or Flatpak access and attachment naming. Share continues to pass the original path, with checks before dispatch and clipboard publication. The pinned mail routing remains in place. The user closed the delayed-read finding so security review can continue on the rest.

## Verification

- `QT_QPA_PLATFORM=offscreen python -m pytest -q -p no:cacheprovider tests` passed all 280 tests in 31.04 s. This includes the saved-path replacement, pinned mail environment, and bounded launcher tests.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, and `mypy pdf_signer tests` passed across 130 files.
- `python -m pip --disable-pip-version-check wheel --no-index --no-deps --no-build-isolation <temporary source copy> -w <temporary build directory>` built `pdf_signer-0.1.0-py3-none-any.whl`.
- `git diff --check` passed.

The runner's two Windows skips protect POSIX signal-zero liveness probes. Both ran on Linux. The UI tests have no skip. The existing runner S603 suppressions cover backend argument lists passed without a shell (PY-SEC-2). The existing BLE001 suppressions in the service and worker convert boundary exceptions to safe results without logging paths (PY-ERR-2 and PY-LOG-3). This step adds no suppressions or skips.

## Still open

The user's KDE/Wayland live check remains pending. Check the actual Thunderbird attachment, Telegram chat chooser, WhatsApp Web clipboard and folder handoff, file selection and copying in Dolphin, and transfer to a paired KDE Connect phone. The offscreen suite uses fake launchers.

## Noticed, not touched

No out-of-scope defects recorded.
