# Architect review, task-007 round 3

Read: forms_save.py, forms_audit.py (serialize_form_output), tests/test_forms_page_selection.py, the new string keys (ru and en present).

- The OpenAction fix is in place. Array, direct, indirect and script-chain destinations that point to a deleted page are dropped, or the save is refused. Destinations on kept pages are preserved.
- The saved bytes are checked for deleted pages and field payloads before the atomic replace. A failure raises SaveError("save.retained_deleted_page"), and the source file stays unchanged (tests assert this).
- Files are within 300 lines (bake 299, forms_audit 125, forms_save 136).
- Not run: the test suite and ruff/mypy. I only read the code, and the tester should run both.
- Minor: `_opens_deleted_page` returns False for GoTo actions with /Next. The serialized audit then refuses the save, which fails safe.
