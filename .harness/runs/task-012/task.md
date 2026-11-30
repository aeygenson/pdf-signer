PDF Signer, task 12 (part 10a-2 of the Windows/macOS work): Word and Pages converters.

Why: on Windows and macOS most users have Microsoft Word (and Pages on a Mac) rather than LibreOffice. The user's converter order (docs/design.md 3.8): Windows: Word, then LibreOffice; macOS: Word, then Pages, then LibreOffice.

Source of truth: docs/design/task-010.md, approved by the user with all decisions accepted, Step 4 "Word/Pages" (script_run, word_windows, word_macos, pages_macos, the unavailable fallback, stale-folder cleanup, tests with exact argv), the Word link-risk guard (Q6: Word is not used for .doc/.rtf/.dot or docx with external links, fields, updateFields or an external template), PowerShell for Word on Windows (no pywin32/comtypes), the shared-app rules on macOS (close only our document, quit Word/Pages only if we started it), and the accepted risk that Word/Pages cannot be network-isolated (macros forced off, read-only open, no link/field update, Word's global Options never changed). Also docs/design.md 3.8, 8a; docs/architecture.md; docs/python-guidelines.md. Tasks 10 and 11 are merged: the platform base, converters as objects with convert(src, outdir, cancel) (LibreOffice only), the Windows job runner, CI on linux/windows/macos-arm with screenshots. Build on them and do not restructure them.

macOS is Apple Silicon only (user decision 2026-11-30). Do not add Intel paths or CI jobs.

## Also include (small follow-ups from earlier reviews)
1. task-010 Security: on macOS, Cancel or time-out kills osascript and could skip restoring Word's automation security. Make the restore survive Cancel and time-out, or make the Word backend unavailable when it cannot be guaranteed.
2. task-011 Security, medium, pdf_signer/core/convert.py:108: the source is copied before the ZIP size check. Bound the copy for ZIP candidates and keep the directory checks on the private copy.
3. task-011 Security, medium, pdf_signer/ui/save_actions.py:149: the Windows size limit can let Save/Save As commit an output that the program then refuses to reopen. Check the baked size before commit, or make reopen work for what Save allowed.
4. CI: the macOS LibreOffice Homebrew cask sometimes fails with a checksum mismatch right after a new LibreOffice release (seen on 2026-11-30 with 26.8.3, while the next run passed). Make the macOS install step retry with a short wait (and a brew update) before failing, still failing with a clear message if it never installs. Do not skip LibreOffice.

## How this task runs (orchestrator constraints)
- The design is already written. The architect writes only a short task design (docs/design/task-012.md) mapping Step 4 plus the four follow-ups to files and tests, and states which real-OS behaviour CI can prove (Word and Pages are NOT installed on GitHub's runners, so their real runs stay unproven until the user's deferred live check; the PowerShell and AppleScript texts, argv, escaping, the guard and the fallback are proven by tests).
- Plan for ONE developer round for all the work. Remaining rounds are for fixes from real CI, which the orchestrator runs by pushing the task branch (CI triggers on harness/**) and reports back with exact failing tests and log lines.
- Never build PowerShell/AppleScript text from user paths: pass paths as arguments or environment values. Tests must cover paths with spaces, Cyrillic, quotes, apostrophes, $(...), backticks and semicolons.

## Rules
- OS code only where docs/architecture.md allows it. Linux behaviour must not change.
- Files <= 300 lines, strings ru and en, gate clean, no new runtime dependency.
- User rule: whiteout is a visual cover, not redaction; do not reopen redaction topics. Do fix real issues (macros, injection, overwriting the source, secrets in logs).

## Acceptance
- Tests for Step 4 and the four follow-ups; full suite and gate green locally on Linux.
- CI green on linux, windows and macos-arm (the orchestrator checks it on GitHub).
- No live check on Windows/Mac now (no machines); the deferred steps in docs/run-from-source.md cover Word and Pages. A quick Linux check by the user or orchestrator: a .docx still converts with LibreOffice as before.
