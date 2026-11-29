Design updated: `docs/design/task-009.md`, new section 9 (addendum).

- Cause: Qt uses `Mode.Active` for both a hovered toolbar button and a highlighted menu row, and `ui/icons.py:94` maps Active to the highlighted colour, so hovered toolbar icons turn white.
- Fix: `SvgIconEngine(menu=...)`. The toolbar icon maps Active to the normal colour. The menu icon maps Active to the highlighted colour. `ToolbarStyle` swaps an action to the menu icon only while `QMenu.hovered` highlights it, and restores it on hover change or `aboutToHide`.
- Tests a–d are listed in section 9: toolbar hover stays dark in the light theme, and a highlighted menu row is the highlighted colour.

Nothing was run; this was a docs-only change.
