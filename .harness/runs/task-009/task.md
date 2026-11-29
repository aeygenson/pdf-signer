PDF Signer, task 9 (small): icons on the toolbar and in the menus (docs/design.md 3.7 "Значки", section 10 item 9).

Why: the toolbar is text only and takes too much room. The user wants icons, with text optional.

Source of truth: docs/design.md 3.7 (updated 2026-11-29), 8a; docs/architecture.md (cross-platform rule; resources/ holds icons); docs/python-guidelines.md (gate stays clean). Tasks 1-8 are done and merged. Build on them and do not restructure them.

## What the user gets
1. Every toolbar action has an icon: open, zoom in/out, fit width/page, thumbnails, the tools (text, date, check, cross, whiteout), share, forms toggle, settings, and any other toolbar items. The same icons appear next to the matching menu items. The Signature and Initials buttons keep their signature thumbnails.
2. A setting "Toolbar style" / «Вид панели»:
   - "Icons only" — the default, with a tooltip on every button: the translated name plus the shortcut;
   - "Icons and text";
   - "Text only" — today's look.
   It applies at once, without a restart, and is stored in settings with no migration needed (a new field with a default).
3. Icons look the same on Linux, Windows and macOS and follow the theme: light, dark and "as the system". In dark theme they are recoloured, so they are never black on dark. Disabled actions look disabled. They are sharp on HiDPI: SVG, no blurry PNG scaling.
4. Widgets that are not actions (zoom percentage, text size and colour) stay as they are, but must still fit in "Icons only" mode.

## Rules
- Bundle ONE icon set as SVG files in pdf_signer/resources/icons/, with a free licence compatible with AGPL-3.0. Lucide (ISC) is suggested; the architect confirms the licence and the exact icons. Ship the licence file and record the source and version. Only the icons actually used, no whole icon pack. No runtime dependency: plain SVG files loaded with Qt (QtSvg is already part of PySide6; confirm). Do not depend on the system icon theme (it is missing on Windows/macOS), and do not mix sets.
- One small icon module (for example ui/icons.py) maps action key to file and builds theme-aware QIcons. It recolours them when the theme changes. Actions get their icons in one place, not scattered.
- Packaging: icons must be included in the wheel/installer (check package data), and installed builds must not lose them.
- Files <= 300 lines, strings ru and en, gate clean. No change to behaviour other than the look and the new setting.

## Acceptance (tests plus the user's live check)
- Tests: every toolbar action has a non-null icon, and every icon file exists and is valid SVG. The licence file is present. The setting switches QToolBar's toolButtonStyle among the three modes, is saved and reloaded, and defaults to icons only. Tooltips contain the translated name and the shortcut. Switching the theme produces recoloured icon pixels (light vs dark differ, and the dark icon is light on dark). The wheel contains the icon files. i18n parity.
- The user's live check on KDE/Wayland (HiDPI): all three toolbar styles; light and dark theme switching live; icons sharp; tooltips; menus show icons; nothing is cut off at the normal window width.
