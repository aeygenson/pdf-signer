PDF Signer, task 13 (part 10a-3 of the Windows/macOS work): Share on Windows.

Why: the Share menu works on Linux only. On Windows the user needs mail with the PDF attached, Telegram/WhatsApp desktop when installed, Evernote (web), Show in folder and Copy file.

Source of truth: docs/design/task-010.md, approved by the user with all decisions accepted, Step 5 "Windows share" (host_env, backends, the Windows backend, the Simple MAPI helper, apps, files, strings, tests) and its sections on share; docs/design.md 3.9 (mail = the default mail program with the PDF attached; Windows: Simple MAPI where supported (classic Outlook, Thunderbird); no MAPI client -> "Show in folder" and "Copy file" with the web-mail hint; mailto: is never a fallback; an item shows only when it works; a launch error shows a message and nothing hangs). The Windows system Share dialog is DEFERRED until the live check (user decision Q5): do not build it. Also docs/design.md 8a; docs/architecture.md (OS code only in core/share/ and the allowed places; the menu UI is not changed, it is built from the backend's list); docs/python-guidelines.md. Tasks 10-12 are merged (platform base, Windows job runner, converters, CI on linux/windows/macos-arm with screenshots). Build on them and do not restructure them.

## Orchestrator constraints
- The design is already written. The architect writes only a short task design (docs/design/task-013.md) that maps Step 5 to files and tests and states what GitHub's Windows runner can prove (no Outlook/Thunderbird/Telegram there: MAPI detection, argv, the clipboard file list and Explorer /select are testable; a real mail compose is not) and what stays for the user's deferred Windows live check.
- ONE developer round for all the work; remaining rounds are for fixes from real CI, which the orchestrator runs by pushing the task branch and reports back with exact failing tests and log lines.
- The MAPI helper: no new runtime dependency (ctypes only, or a small PowerShell/argv helper as the design says). Paths with spaces, Cyrillic, quotes, apostrophes, $(...), backticks and semicolons are passed as arguments, never built into script text; tests cover them.
- "Copy file" must put a real file on the Windows clipboard (CF_HDROP / Qt file URL) that pastes into Explorer and chat apps; Show in folder uses explorer.exe /select with the path as one argument.

## Rules
- Linux behaviour must not change. Files <= 300 lines, strings ru and en, gate clean.
- User rule: whiteout is a visual cover, not redaction. Fix real issues (injection, overwriting the source, secrets in logs, running macros/JS). Rare races where a user's own action in a split second changes the outcome are documented as residual risks, not redesigned.

## Acceptance
- Tests for Step 5; full suite and gate green locally on Linux; CI green on linux, windows and macos-arm (the orchestrator checks it).
- If practical, the Windows CI screenshots include the open Share menu.
- The deferred Windows live check steps in docs/run-from-source.md cover mail (Outlook or Thunderbird), no-mail-client fallback, Telegram, Show in folder and Copy file.
