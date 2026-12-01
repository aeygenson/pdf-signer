# Tester round 2
Ran (repo venv, offscreen): full pytest: 926 passed, 19 skipped. ruff check, ruff format --check, mypy: clean.
Read save_actions.py diff and tests/test_save_native_error_ui.py: covers native MuPDF error in viewer reset and in cleanup close; asserts saved warning text, icon, title, file on disk.
Mutation (temp copy, deleted): dropping FzErrorBase from _POST_SAVE_ERRORS makes both new tests fail. Good.
Not run: CI on windows/macos, PyInstaller smoke tests.
