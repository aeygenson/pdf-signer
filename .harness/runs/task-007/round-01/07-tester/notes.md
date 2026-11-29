# Tester notes, task-007 round 1
Ran: full pytest (offscreen Qt) with the project venv: 318 passed before my tests. After adding tests/test_forms_tester.py (4 cases), the full run is 322 passed (ruff, format and mypy clean).
Read: the design, forms tests, the factory and the lint suppressions. The noqa lines are PY-NAME-6/PY-DEF-3 with reasons (Qt overrides), so they are fine.
Added tests: Cyrillic ink in the saved appearance (rotation 0/90), read-only and /Sig edits refused, flatten after an edit on a rotated page (no widgets, AcroForm removed, text kept).
Not done: mutation checks in a temp copy, and live Firefox/Okular checks (no display here). The user still needs to do the live check.
