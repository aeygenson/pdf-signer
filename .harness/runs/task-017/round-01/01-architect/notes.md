# Architect notes, task-017 round 1

Design: `docs/design/task-017.md` (about 190 lines).

Main decisions:
1. Characterization tests go in first, on the old code, for `Settings.load`, `verify_stream_text`
   and `bake`. Each function is then split by phase with the order of audit steps pinned in the
   design (e.g. `audit_data` is the original bytes unless OCG layers exist). Security reviews that list.
2. `atomic_write_bytes` logs a post-commit directory-close error (and a post-commit unlink error).
   The UI gets `_saved_warning` with new ru/en keys `save.saved_title` and `save.after_error`.
   `save.reload_failed` is shown through it too. The steps after `set_document` that fail return True with the warning.
3. Boolean flags become keyword-only. Qt slots (`toggle_dark_pages`, `toggle_thumbnails`,
   `FormActions.toggle`) are connected through small lambdas, so they lose the suppression too.
   Suppressions that remain are only Qt-positional calls (listed in the design). `LibraryStorage.__init__` stays (still calls `_load()`).

Things I found that the task did not list:
- Three more `PLR0915` test suppressions (`test_editing_ui`, `test_open_document_cutout`, `test_scan_ui`)
  are missing from the table. The design adds rows rather than splitting them.
- Three existing test edits are forced by signature changes (`test_password_pdf.py`, `test_viewer.py`).

No product decision needed. I read the code and docs only; I ran no tests (no shell in this role).
