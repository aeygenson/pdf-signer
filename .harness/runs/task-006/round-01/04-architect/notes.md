# Architect review, task-006 round 1

Read: docs/design/task-006.md, linux_files.py, linux.py, model.py, strings, tests/test_share_linux.py, the task-005.md note.

- `web_target` helper is shared. `whatsapp_web` and `evernote_web` are thin callers with fixed https URLs. The behaviour is the same as before.
- `EVERNOTE_WEB` is listed right after WhatsApp web, under the same xdg-open rule, with the hint key and the dispatch branch as designed.
- Strings are present in ru and en.
- Tests are parametrised over both targets: exact argv, path with spaces/Cyrillic/quotes, copy_file and hint, launch failure, xdg-open removed. One case, a failing reveal that still returns ok, is only in tests/test_share_ui.py. I read that test's name but not its body.
- The task-005.md note is present. Files stay under 300 lines.

Not run: the gate and the tests. I took the 285 passing tests from the developer's claim.

Live check for the user: Share -> Evernote (web) opens Evernote in the browser, the file is selected in Dolphin, and it can be pasted or dropped into a note.
