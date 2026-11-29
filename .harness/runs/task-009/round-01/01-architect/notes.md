# task-009 design (architect, round 1)

Design: `docs/design/task-009.md`.

Main decisions:
1. Lucide (ISC, with MIT parts from Feather) SVGs in `resources/icons/` with `LICENSE.txt` and `SOURCE.txt`. One map action key → file in a new `ui/icons.py`. A custom `QIconEngine` renders with `QSvgRenderer` at the real pixel size (sharp on HiDPI) and swaps `currentColor` for a palette colour (normal / disabled / selected).
2. A new `ui/toolbar_style.py` owns all icon work: icons on every action in `window.actions`, tooltips (name + shortcut, whiteout keeps its description), toolbar style, and a palette-change event filter that recolours icons live. `main_window.py` (293 lines, limit 300) gets only 3–4 one-line hooks.
3. New setting `toolbar_style` ∈ icons (default) / icons_text / text, with a load check and a settings-dialog combo. Old files load the default, so no migration. Four ru/en strings.

Facts I found and you may want to know:
- There is no Initials button on the toolbar today, and the Signature button has no thumbnail (thumbnails are in the menu rows). So the Signature button gets a "signature" icon and the menu rows are unchanged.
- QtSvg is present in PySide6-Essentials. `package-data = resources/**/*` already covers the icons; a wheel test checks it.
- I could not confirm the exact Lucide release or every icon name offline. The developer must pin the real release and record it in `SOURCE.txt`.
- "Icons and text" uses text under the icon (narrower than text beside).

I ran no code (architect role). Nothing needs your decision; please approve the design.
