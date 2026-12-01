# Tester, task-016 round 2 (re-check of the three fixes)

**Verdict: approved.**

Read: db.py `_revision` (NULL, non-text, non-decimal, <1 all raise corrupt), test_library_db.py parametrised NULL/real/int/blob/zero cases, test_code_quality.py node-id length check, windows_export.py diff.

Ran:
- Full suite on Linux (main venv, offscreen): 854 passed, 19 skipped (includes ruff, format, mypy gate).
- `pytest --collect-only`: 0 node IDs longer than 200 characters.

Not tested: the Windows private export stage itself (no Windows here; covered by CI), hosted CI/Package, screenshots. Skips are platform-conditional.
