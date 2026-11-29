# Tester, round 3
Read: forms_save.py, forms_audit.py, bake.py diff, tests/test_forms_page_selection.py.
Ran (repo .venv python, code imported from the worktree): pytest = 352 passed; ruff check, ruff format --check and mypy all clean. Files are all <= 300 lines (bake.py is 299).
The new tests cover OpenAction as array, direct, indirect and a JS chain, with the target page deleted or kept, with and without flatten. They also check that save refuses with save.retained_deleted_page, and that detached deleted-field payloads are refused. Source bytes stay unchanged.
I did not run mutation checks in a temporary copy. I did not run a live GUI check.
Open: nothing new found.
