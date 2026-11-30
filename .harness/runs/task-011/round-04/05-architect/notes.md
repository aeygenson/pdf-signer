# Final review, task-011 round 4 (architect)

Verdict: approved, sent to the user because the task needs a live check that only they can do.

Checked against docs/design/task-011.md: the Steps 7 and 8 items are in the harness change list (ci.yml, open_events, shortcuts, ci_screenshots, real-OS tests, zip_bounds and the convert_archive preflight, docs). The round 3 and round 4 fixes (file-open deferral during save and document operations) are in line with the design. I did not run the suite myself; I relied on the tester's report (531 passed, 10 skipped).

Security's two medium findings are still open. They are narrow edge cases and do not break the design:
1. Windows save, `save_actions.py:149`: an edit that grows a PDF past the 128 MiB open limit replaces the destination, then the reload fails. The old document stays active and an error is shown.
2. `convert.py:108`: an oversized ZIP-based Office file is copied in full before the preflight rejects it. This wastes temporary space and I/O.

Both are worth a follow-up task. I did not reject because they are medium and outside what the design set out to fix.

## What the user should check
- On Linux: the program still opens a PDF and a .docx, and the shortcuts work as before. Opening a file from the file manager ("Open with") should also work.
- The orchestrator must confirm on GitHub that CI is green on all four runners (ubuntu-24.04, windows-2025, macos-15, macos-15-intel). The Windows and macOS screenshot artifacts (light and dark theme, toolbar, one open menu) should be shown to the user.
- CI is not visible to the agents. This was not confirmed here.
