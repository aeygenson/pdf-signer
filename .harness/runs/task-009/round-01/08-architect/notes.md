# Architect review, task-009 round 1

Read: design (incl. section 9 addendum), `ui/icons.py`, `ui/toolbar_style.py`, the hooks in `main_window.py`, `app.py`, `settings.py`, the settings dialog, the strings, SOURCE.txt, and the test names in `tests/test_icons.py`.

Matches the design:
- Icon map, engine (`menu` flag, `Active` colour only for menus), `make_icon`, `KeyError`/`ValueError` cases.
- `ToolbarStyle`: three styles, signature button follows, tooltips, palette-change refresh, menu hover restore.
- `toolbar_style` setting with a default and a loader check, four ru/en strings, one settings dialog row.
- `AA_DontShowIconsInMenus` set to False; SOURCE.txt records Lucide 1.84.0.

Small differences, no behaviour change: `page.delete` uses `trash` instead of `trash-2` (recorded in SOURCE.txt because 1.84.0 has no `trash-2`). The `noqa` lines are Qt overrides (N802) and a fixed-argument subprocess (S603), each with a reason.

Not run: I have no shell, so I did not run the test suite or the gate. The tester should run both.

Live check for the user is in the design (KDE/Wayland, HiDPI).
