# Tester notes, task-007 round 2

Read: forms_audit.py, the bake.py audit hook, the round 2 developer and architect notes, and the existing tests.

Ran (with the main checkout's venv):
- `QT_QPA_PLATFORM=offscreen pytest -q`: 325 passed before my change.
- ruff check, ruff format --check and mypy on tests: clean.
- Added `test_flattened_whiteout_leaves_no_cyrillic_value` to tests/test_forms_tester.py. It runs on normal and rotated pages. A Cyrillic field value under a flattened whiteout must not appear in the text, in any object, or in any raw stream. It passes (6 passed in that file).
- Turned one condition around in a temporary copy of HEAD: the `any(...)` check in `verify_form_objects` became `not any(...)`. 5 tests failed, including the new ones, so they can fail. The copy is deleted.

Not run: the live Firefox/Okular check on KDE/Wayland. It is left to the user.
Open issues: none.
