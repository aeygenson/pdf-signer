# Final review, task-012 round 2 (architect)

Read: docs/design/task-012.md, word_windows.py, script_run.py, the security handoff. I did not re-run the suite (the tester's round 2 log shows 619 passed, 10 skipped).

Result: approved. The work follows the design, including the round 2 fixes (Windows Word process kill by PID and creation time, macOS cleanup that survives Cancel and time-out).

Security's medium finding (word_windows.py:61): when policy blocks PowerShell, a nonzero exit with no marker becomes `convert.failed` and LibreOffice is skipped. The design, section 2, says "exit code != 0 or no marker = FAILED", and the code does exactly that. So this is not a gap against the approved design. It is a narrow limitation I accept for now. If you want a fallback on PowerShell startup denial, it is a small follow-up task.

What only you can do:
- Check on Linux that a .docx still converts with LibreOffice as before.
- Later, the deferred live check of Word and Pages. The steps are in docs/run-from-source.md. CI cannot prove these, because Word and Pages are not installed on GitHub's runners.
- Confirm that CI is green on linux, windows and macos-arm. The orchestrator checks this.
