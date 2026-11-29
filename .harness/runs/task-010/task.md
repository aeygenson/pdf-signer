PDF Signer, task 10a: Windows and macOS support in the code, with tests on all three systems in CI (docs/design.md 3.8, 3.9, 8a, section 10 item 10a; docs/architecture.md "Cross-platform from the start").

## SCOPE CHANGE (user decision, 2026-11-29: "Split into tasks")
The design's 8 steps cannot fit in 5 rounds. task-010 now covers ONLY design Steps 1-3:
1. platform base (done);
2. Windows runner, plus the Security fix: contain the helper in the job object BEFORE it runs, with a test; and the Word link-risk guard (done), plus the Security fix: bound the ZIP central directory before the entry limit is checked;
3. converter refactor: convert_types, office/libreoffice.py, per-OS converter_find with LibreOffice only, the convert(src, outdir, cancel) chain in convert_to_pdf, strings, ConvertActions key; the existing Linux tests stay green.
Also mark CI results and screenshots in docs/run-from-source.md as planned, not existing.
Steps 4-8 (Word/Pages converters, Windows share, macOS share with PyObjC, open-with and shortcuts, CI with screenshots) move to separate later tasks that reuse docs/design/task-010.md. The macOS automation-security restore finding belongs to the Word/Pages task. The final review judges Steps 1-3 and these fixes only; the "What the user gets", CI and acceptance items below that belong to Steps 4-8 are out of scope for this task.


Why: the user will use the program on Windows and macOS (Intel and Apple Silicon) as well as Linux. The user has NO Windows machine or Mac for now (user decision, 2026-11-29: do the work now, test on real machines later). So this task is accepted on tests and green CI only; the live check on Windows and macOS is deferred. Installers (.exe / .app) are NOT part of this task: they are task 10b. Here the program must run from source on Windows and macOS with every feature working.

Source of truth: docs/design.md 3.8 (converter list per OS), 3.9 (share per OS, mail = default mail program), 8a; docs/architecture.md cross-platform rule (only paths.py, core/platform.py, core/share/, packaging/ may know the OS); docs/python-guidelines.md (gate stays clean). Tasks 1-9 are done and merged. Build on them and do not restructure them.

## What the user gets
1. Data paths: %APPDATA%\pdf-signer on Windows, ~/Library/Application Support/pdf-signer on macOS (settings, signature library, recent files, logs). POSIX permission bits are skipped silently on Windows. Linux paths do not change and nothing is migrated.
2. Opening Word/LibreOffice documents (3.8), with the same UI, progress, Cancel and time-out as on Linux:
   - Windows: Microsoft Word through automation (export to PDF), then LibreOffice (soffice.exe in Program Files, detected).
   - macOS: Microsoft Word, then Pages (export through AppleScript/osascript), then LibreOffice (/Applications/LibreOffice.app/Contents/MacOS/soffice), detected rather than guessed.
   - The converter lookup returns an object with convert(src, outdir, cancel), per design 3.8. The task-8 rules hold for every converter: the source is never changed, macros never run, no link updates, offline where the platform allows it, the whole process tree is killed on Cancel or time-out, the temp dir is removed, and the user's open Word/LibreOffice/Pages is not disturbed. Where a rule cannot be met by a converter (for example, network isolation for Word), the architect says so in the design and asks the user.
   - No converter: a translated per-OS message (for example "Install Microsoft Word or LibreOffice").
   No new runtime dependency without asking. If Word automation needs pywin32 or comtypes, the architect asks the user first; a plain subprocess/PowerShell route is preferred if it is safe.
3. Share (3.9), through the existing ShareBackend interface. The menu code is not changed:
   - mail: the default mail program with the PDF attached (Windows: Simple MAPI where supported, otherwise the system share sheet; macOS: the system share mechanism, usually Apple Mail). mailto: is not a fallback. With no mail program, show "Show in folder" and "Copy file" with the web-mail hint, as on Linux;
   - Windows: the system Share dialog; macOS: the system share sheet (Mail, Messages, AirDrop, and WhatsApp and Telegram when installed); Telegram and WhatsApp desktop apps when installed; Evernote (web) as on Linux;
   - "Show in folder" (Explorer /select, Finder reveal) and "Copy file" (a file on the clipboard that pastes into Explorer/Finder and chat apps).
   An item is shown only when it works on that machine. A launch error shows a message, and the program does not hang.
4. "Open with": the program accepts a file argument on Windows and macOS. On macOS this includes the Apple open-file event (QFileOpenEvent), so double-click and drag onto the Dock icon work. File association and registration belong to task 10b; here only the handling in the code is done.
5. Fonts, HiDPI, themes (light/dark/system), the icons from task 9, and the dialogs all work on Windows and macOS. Keyboard shortcuts use Qt standard keys, so they become Cmd on macOS. The design names any shortcut that changes.

## CI (new)
- GitHub Actions workflow: the full pytest suite plus the ruff/mypy gate, on ubuntu, windows and macos (Apple Silicon, and Intel if a runner is available; the architect checks the current runner labels), Python 3.14, offscreen Qt. Tests that need a real Word, Pages or LibreOffice skip with a reason when it is missing. The workflow uses no secrets, does not publish anything, and runs on pull requests and on pushes to main.
- Screenshots (user wish: use GitHub's virtual Windows and Mac): on the windows and macos runners, start the real program on their desktop session (not offscreen) with a sample PDF and take screenshots of the main window in light and dark theme, with the toolbar and one open menu if practical. Upload them as workflow artifacts so the user can look at them on GitHub. Linux may use offscreen. A screenshot step that fails must fail the job, not pass silently.
- The harness cannot see CI results. The developer and tester run what they can locally, using fakes for the per-OS code. The orchestrator checks the CI run on the PR before the live check.

## Rules
- All OS-specific code lives only where docs/architecture.md allows it. Every per-OS backend is selected in one place and tested on every OS by substitution (fake platform, fake processes), so Linux CI covers the Windows and macOS logic and the real CI runners cover the real APIs.
- argv lists only, no shell, timeouts; reuse core/share/runner.py and its process-tree kill, extended for Windows (job object or taskkill /T) and macOS. AppleScript/PowerShell text must never contain an unescaped user path: pass paths as arguments, not by string-building.
- Logs: extension and outcome only, never full paths or document content (PY-LOG-3).
- Files <= 300 lines, strings ru and en, gate clean. Linux behaviour must not change.
- Security note (user rule): whiteout is a visual cover, not redaction. Do not reopen redaction-recoverability topics. Do fix real issues: running macros or JS, overwriting the source, secrets in logs, command injection.

## Acceptance (tests, CI and the user's live check)
- Tests: path selection per OS; the converter order and detection per OS with fakes; exact argv or script for every converter, with paths that contain spaces, Cyrillic, quotes and apostrophes, and no injection; cancel and time-out kill the tree; share-method detection per OS with fakes; the macOS open-file event opens the document; i18n parity. CI is green on all runners.
- No live check by the user in this task (no Windows/Mac machine yet). The CI runners are the real-OS evidence: CI must actually run the per-OS backends' real-API smoke tests where a runner allows it (for example the path selection, process-tree kill, Show in folder command building, the macOS open-file event, and LibreOffice conversion if the architect installs it on the runner), not only fakes. The architect lists which real-OS behaviour CI proves and which stays unproven until the deferred live check.
- Still write the deferred live-check steps, in short steps the architect writes into docs (for example docs/run-from-source.md: install Python 3.14, clone, venv, pip install, run):
  - on Windows: run from source; open a PDF and sign it; save; open a .docx through Word (and through LibreOffice if it is installed); share by mail and through the system Share dialog; Show in folder; light/dark theme;
  - on the Mac, the same, plus Pages and the share sheet, and opening a file by dropping it on the Dock icon while the program is running.
