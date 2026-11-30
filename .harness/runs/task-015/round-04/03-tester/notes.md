# Tester, round 4
Read: round-3 test diffs (tests/test_packaging_launcher.py, tests/test_packaging_metadata.py).
- Launcher test now runs with cwd=ROOT and PYTHONPATH=ROOT, so it no longer depends on the caller's directory.
- The secret-binding check is now a helper that flags any `secrets` word, case-insensitive, after removing the literal signing step label. Seven negative cases check that it fails (secrets.X, secrets['X'], toJSON(secrets), folded YAML, SECRETS, `secrets: inherit`).
Ran: `QT_QPA_PLATFORM=offscreen python -m pytest -q` with the main checkout's venv: 714 passed, 17 skipped. This includes the ruff/mypy/format gate in test_code_quality.
Not run: mutation checks in a temporary copy (the negative cases already exercise the check); CI on Windows/macOS (the orchestrator pushes the branch); the user's live checks.
