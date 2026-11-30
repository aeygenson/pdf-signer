# Architect notes, task-012 round 1

Design: `docs/design/task-012.md` (maps task-010 Step 4 + the 4 follow-ups to files and tests; one developer round).

Main decisions:
1. Word/Pages/script_run/detect follow task-010 Step 4 as approved. `word_guard` and the unavailable fallback already exist in the tree, so the design does not redo them.
2. Follow-up 1 (macOS Word security restore): a read-only **probe** first saves the current value; the restore runs from a Python `finally` as a separate non-cancellable osascript, so Cancel/time-out cannot skip it. If the restore fails twice, Word is marked unavailable for the session. A hard crash of our process in that window is accepted and documented (Word restart resets).
3. Follow-ups 2-4: ZIP candidates bounded by `fstat` before and during the copy (64 MiB, shared constant); `save_pdf` refuses a >128 MiB output on Windows before commit (`error.pdf_too_large`); macOS Homebrew install loop of 4 attempts with `brew update` and 30/60/90 s waits and a clear `::error::`.

CI proves: scripts, argv, escaping, guard, fallback, cleanup logic, size checks, retry text. It does not prove real Word/Pages runs (deferred live check in `docs/run-from-source.md`).

Not run: nothing (docs-only role). No questions for you; I took the architect defaults.
