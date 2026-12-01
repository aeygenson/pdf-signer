# Tester round 3
Read: storage.py diff (_same_file, samefile on target and its parents vs db/legacy paths/backup dir), new test_export_refuses_case_alias.
Ran: full suite with main venv, offscreen: 856 passed, 19 skipped (includes ruff/mypy gate test).
Extra (temp test, removed): export to a symlink and a hardlink of library.sqlite3 is refused, db unchanged.
Not run: mutation copy (skipped); real case-insensitive FS (Linux only; test emulates via stat patch). CI on Windows/macOS will cover it.
Open: none.
