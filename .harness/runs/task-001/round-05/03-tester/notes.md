# Tester, round 5
Ran: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` -> 36 passed (before), 37 passed (with my new test).
Read tests/test_thumbnail_panel.py and the round-5 diff: panel toggle (F4/toolbar/divider collapse), top page preserved, fit re-applied on resize, size controls (menu + Ctrl+wheel), persistence, clamping of invalid values are all tested.
Added tests/test_thumbnail_limits.py: size clamps at 400/100 via menu actions, current thumbnail follows the page, page-number label.
Not run: mutation checks in a temp copy, install/uninstall rerun (unchanged since round 2), real Wayland display.
