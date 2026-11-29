# Tester, task-010 round 1 (Step 1: platform base)

Ran (main venv, offscreen Qt, worktree code confirmed imported):
- full pytest: 440 passed, 2 skipped (96 s)
- ruff check, ruff format --check, mypy pdf_signer tests: all clean

Weakened-check signs reviewed: the skips are POSIX-only guards (grp/pwd, FIFO, owners) with reasons; marks in tests/platform_marks.py are skipif by OS. The one noqa in platform.py (PLC0415, winreg import) has a rule ID and reason. No issue.

Mutation checks (temp copy, deleted): dropping is_absolute() on registry/ProgramFiles paths -> test_windows_office_candidates fails; dropping the APPDATA/XDG absolute check -> 4 tests fail. Tests can fail.

Not tested / open: real Windows/macOS behaviour of fsutil (win32 branches, macOS permission checks) is only covered by CI runners, which I cannot see. Only Step 1 exists so far; converters, share, QFileOpenEvent, CI workflow come in later steps.
