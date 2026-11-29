# Tester notes, task-006 round 1
Read: design/task-006.md, the diff (linux.py, linux_files.py, model.py, strings, tests, task-005.md note).
Ran (project venv, offscreen Qt): full pytest 285 passed; ruff check, ruff format --check and mypy clean. Files <= 300 lines (test_share_linux.py is exactly 300).
Mutations (in temporary copies, deleted): changed the Evernote URL -> evernote test fails; routed evernote_web to whatsapp_web -> test fails. Both are caught.
Covered by the developer's tests: listing with/without xdg-open, order after WhatsApp, exact argv, a path with Cyrillic/quotes/spaces, hint, copy_file, launch failure (no copy, no reveal), UI clipboard and hint when reveal fails, WhatsApp parametrised with the same checks.
Not run: live check in a browser/Dolphin (user's check). The Evernote URL was not verified (no network).
I added no tests; the existing ones are enough.
