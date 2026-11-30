# Tester, round 3
Read: round-3 diff (runner.py, word_windows.py, script_run.py, word_windows_script.py) and the new tests in test_office_boundary.py / test_office_scripts.py.
Ran: full suite with the shared venv: 624 passed, 10 skipped (includes the ruff/mypy gate test).
Findings: the startup-denial fallback (Popen winerror 5/577/1260, or exit code in the NT denial set with empty output) falls back to LibreOffice. It stays a failure when the "started" marker was printed or the code is 1. The tests cover all 5 cases. The "started" marker is checked to come before New-Object ComObject. The noqa in runner.py was moved with the Popen call and keeps its rule ID and reason.
Not done: mutation checks in a temp copy (skipped; the suite takes over 2 minutes). Word and PowerShell real runs on Windows/macOS are unproven, as the design says.
