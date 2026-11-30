PDF Signer, task 14 (part 10a-4 of the Windows/macOS work): Share on macOS, a "Yahoo Mail (web)" item on all systems, and CI stability fixes.

Why: the Share menu works on Linux and Windows but not on the Mac. The user's mail (2026-11-30): on the Mac they use Apple Mail; on Windows sometimes Outlook and sometimes web mail; they use Yahoo Mail both in a browser and in mail programs.

Source of truth: docs/design/task-010.md, approved by the user with all decisions accepted, Step 6 "macOS share" (the PyObjC pin, macos*.py, tests with a fake bridge) and its share sections; decision Q4: PyObjC (pyobjc-core, pyobjc-framework-Cocoa), exact pins, installed ONLY on macOS through an environment marker, MIT licence; mail = Apple Mail compose with the PDF attached when Apple Mail is the default; another default mail app is reached through the system share sheet only if it has a sharing extension. docs/design.md 3.9 (an item shows only when it works; a launch error shows a message; nothing hangs; mailto: is never a fallback; no mail app -> Show in folder / Copy file + web-mail hint). macOS: the system share sheet (Mail, Messages, AirDrop, WhatsApp and Telegram when installed), Telegram/WhatsApp apps when installed, Evernote (web), Show in folder (Finder reveal), Copy file (a real file on the pasteboard). macOS is Apple Silicon only. Also docs/design.md 8a; docs/architecture.md; docs/python-guidelines.md. Tasks 10-13 are merged (platform base, runner, converters incl. Word/Pages, Windows share, CI on linux/windows/macos-arm with screenshots). Build on them and do not restructure them; the menu UI stays as it is and is built from the backend's list.

## Also in this task
1. New share item «Почта Yahoo (веб)» / "Yahoo Mail (web)" on Linux, Windows and macOS, the same pattern as "Evernote (web)": open https://mail.yahoo.com/ in the default browser, copy the file to the clipboard and show it in its folder, with a hint ("create a new message and paste or drag the file"). Always shown (like Evernote web). Strings ru and en. Update docs/design.md 3.9 accordingly.
2. Flaky tests found by the orchestrator:
   - tests/test_share_ui.py::test_launcher_failure_reaches_ui_without_blocking_it timed out in waitUntil (5000 ms) once on the macos-arm runner (GitHub run 46400102196), while the same commit passed in a parallel run. Make the wait robust on slow runners without hiding a real hang.
   - tests/test_convert_process.py::test_conversion_kills_children_and_removes_workspace[exit] fails about once in three local runs on the orchestrator's Linux machine (a /proc probe race, ProcessLookupError seen earlier). Fix the race in the test or the code it reveals; do not just retry.
3. CI: the Homebrew LibreOffice cask has had a broken checksum for hours after the 26.8.3 release (4 attempts with brew update all failed once). Make the macOS LibreOffice install not depend on that cask alone: for example, if the cask fails, download the official .dmg for Apple Silicon from download.documentfoundation.org for the version the cask names, or the previous stable version, and verify it against the SHA-256 the Document Foundation publishes next to it; then fail clearly if nothing verified installs. The architect decides; keep the "LibreOffice must be present" rule.

## Orchestrator constraints
- The architect writes only a short task design (docs/design/task-014.md) mapping Step 6 and the items above to files and tests, and states what GitHub's macOS runner can prove (PyObjC import and the bridge, Finder reveal argv, pasteboard file URL, the share-service list, the open Share menu screenshot) and what stays for the user's deferred Mac live check (Apple Mail compose with the attachment, AirDrop, Messages, Telegram/WhatsApp). The user expects a Mac around 2026-12-07.
- ONE developer round for all the work; remaining rounds are for fixes from real CI, which the orchestrator runs by pushing the task branch.
- Paths only as arguments or NSURL objects, never in script text. Tests cover spaces, Cyrillic, quotes, apostrophes, $(...), backticks and semicolons.

## Rules
- Linux and Windows behaviour must not change except the new Yahoo item. Files <= 300 lines, strings ru and en, gate clean. PyObjC is the only new dependency, macOS only.
- User rule: whiteout is a visual cover, not redaction. Fix real issues (injection, overwriting the source, secrets in logs). Rare races where the user's own action in a split second changes the outcome are documented as residual risks, not redesigned.

## Acceptance
- Tests for Step 6 and the items above; full suite and gate green locally on Linux (run the suite three times to show the flaky test is fixed); CI green on linux, windows and macos-arm.
- The macOS CI screenshots include the open Share menu.
- docs/run-from-source.md Mac live-check steps cover Apple Mail with attachment, the share sheet, Show in folder, Copy file, Yahoo web.
