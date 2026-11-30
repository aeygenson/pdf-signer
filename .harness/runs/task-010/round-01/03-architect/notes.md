# Architect, task-010 round 1 (after the user's answers)

Design: docs/design/task-010.md. The user's six answers are now recorded in it (Decisions section, now marked accepted) and in docs/design.md 3.8 and 3.9.

Main decisions:
- Word on Windows runs through PowerShell, with no pywin32 or comtypes. No network isolation for Word, Pages or LibreOffice on Windows and macOS.
- On macOS, PyObjC is the only new dependency (exact pins, macOS only). The Windows system Share dialog is deferred until the live check.
- CI uses ubuntu-24.04, windows-2025, macos-15 and macos-15-intel, as proposed.

I did not run any code or tests; this step only edited docs. Next: the developer follows the Steps.
