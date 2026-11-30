# Architect final review, task-014 round 3

Verdict: approved, sent to the user for the deferred Mac live check.

## What I checked
- docs/design/task-014.md against the changed files in the harness facts: Yahoo item (model, linux, windows, macos, strings), macOS share (macos.py, macos_bridge.py, macos_files.py, tests with a fake bridge), flaky-test fixes, and the LibreOffice install script with CI.
- Round 3 changed only tests/test_share_macos.py (Windows fixture filename). It is test-only and follows the design.
- I did not run the suite or CI myself. I relied on the tester's and security's round 3 approvals.

## Security's open findings (accepted, not blocking)
- Medium, macos_bridge.py:198: a very slow installed share service can receive the file after the worker has already timed out. This is a narrow race that only happens with a hanging service. Treat it as a residual risk. Mention it in the Mac live check.
- Low, linux.py:33-56: Yahoo is hidden when xdg-open is missing. This copies the existing Evernote and WhatsApp web pattern, which the design says to reuse. It also matches design.md 3.9 ("an item shows only when it works"). I accept it. It changes nothing on a normal desktop.

## For the user: Mac live check (about 2026-12-07)
Follow docs/run-from-source.md, steps 5 and 6:
1. Apple Mail compose with the PDF attached (Apple Mail is the default).
2. The system share sheet: Messages, AirDrop, Telegram and WhatsApp if installed.
3. Show in folder (Finder reveal).
4. Copy file, then paste it into Finder and into a chat.
5. Yahoo Mail (web): the browser opens, the file is copied, a folder window opens, and the hint appears.
6. Also check CI is green on linux, windows and macos-arm, and that the macOS screenshots include the open Share menu.
