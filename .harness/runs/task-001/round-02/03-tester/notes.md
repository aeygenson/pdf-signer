# Tester, round 2
Ran: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` -> 29 passed.
Ran install.sh in temp HOME: succeeded; launcher is `exec <venv>/python -I -m pdf_signer`.
Planted pdf_signer/__init__.py and fitz.py in the cwd: launcher ignored them (no PWNED output); the app started (timeout hit).
Ran uninstall.sh with stdin empty: all removed except settings.json (kept because the "Delete settings?" prompt got no answer; the app wrote it when I launched it). Library untouched.
Not run: GUI checks on a real display, the 120-page open (covered by existing tests from round 1). No mutation testing this round (only install.sh changed).
