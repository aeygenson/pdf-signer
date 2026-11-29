# Tester notes, task-009 round 1

Ran (main checkout's .venv, PYTHONPATH = worktree, QT_QPA_PLATFORM=offscreen):
- Full suite: 424 passed, 2 skipped. tests/test_icons.py: 12 passed, nothing skipped (wheel build ran).
- ruff check, ruff format --check, mypy: clean.
- Read icons.py, toolbar_style.py, test_icons.py, test_settings.py additions against the design: icons, licence/version, three styles live and saved, defaults/invalid value + .bad, tooltips en/ru, theme recolour, disabled, HiDPI, wheel, hover addendum are all covered.
- Silenced checks: the only suppressions are N802 (Qt overrides) and S603 (fixed pip call), each with a rule ID and a reason. Fine.
- Mutations (temporary copy, deleted): inverted menu-hover condition -> 4 tests fail; swapped icons_text style -> 1 test fails.

Not tested: live KDE/Wayland HiDPI look, macOS menu icons (item 10).
