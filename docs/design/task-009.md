# task-009: toolbar and menu icons, "Toolbar style" setting

Source: `docs/design.md` 3.7 "Значки", section 10 item 9; `docs/architecture.md`
(`resources/` holds icons); `docs/python-guidelines.md`.

## Goal

Every toolbar action and the matching menu item gets an SVG icon from one bundled
set (Lucide). A new setting "Toolbar style" / «Вид панели» switches the toolbar among
icons only (default, with tooltips), icons and text, and text only. Icons follow the
light/dark theme, look disabled when disabled, and stay sharp on HiDPI. No other
behaviour changes.

## Out of scope

- No new actions, no new shortcuts, no layout redesign of the toolbar.
- No icons in dialogs, the status bar, the thumbnail pane, the search bar buttons,
  the signature menu rows (they keep their thumbnails) or the library dialog.
- No icon theme from the OS, no second icon set, no icon editor or user icons.
- No change to the theme code (`themes.py`) or to the `version` of settings.
- Freezing/installer packaging of resources (plan item 10) — only the wheel is checked here.

## Facts found in the code

- Actions are all created by `MainWindow._action(key, handler, shortcuts, checked=)`
  (`ui/main_window.py:113`) and stored in `window.actions[key]`; texts are set from
  `tr(key)` in `MainWindow.retranslate` (`main_window.py:130`), which runs after every
  controller exists (and again on language change and `set_document`).
- Toolbar built in `ui/viewer_actions.py:66` (`build_toolbar`); other controllers insert
  into it: `save_actions.py` (save, save.as), `share_actions.py` (share),
  `form_actions.py` (form.highlight), `tools.py` (tool.text/date/check/cross/whiteout +
  size spin + colour combo), `signature_menu.py:145` (a `QToolButton` with a menu,
  text "Signature", no thumbnail on the button itself; thumbnails are in the menu rows).
  There is no separate Initials button on the toolbar; initials are menu rows.
- Whiteout already has a long tooltip (`tools.py:149`), also stored as status tip.
- `main_window.py` is 293 lines; the limit is 300 (`tests/test_file_size.py`). New logic
  must live in new modules; `main_window.py` gets only a few one-line hooks.
- `pyproject.toml` already has `package-data = resources/**/*`, so `.svg` and licence
  files under `resources/icons/` are packaged. The wheel test proves it.
- QtSvg is part of PySide6-Essentials (`PySide6/QtSvg.abi3.so` present in the venv).
  Do NOT rely on the Qt image-format or icon-engine SVG plugins; render with
  `QSvgRenderer` ourselves.
- Existing resource lookup style: `Path(__file__).resolve().parents[n] / "resources" / ...`
  (`core/fonts.py:14`). Use the same.

## Changes

### 1. Resources: `pdf_signer/resources/icons/`
- One `*.svg` per icon (Lucide, stroke icons with `stroke="currentColor"`), only those in
  the table below.
- `LICENSE.txt`: the Lucide licence file copied verbatim (ISC for Lucide, plus the MIT
  notice for the parts derived from Feather, which Lucide's LICENSE contains). ISC and MIT
  are compatible with AGPL-3.0-only.
- `SOURCE.txt`: project URL (https://lucide.dev), the exact release version the files were
  taken from, the date, and the file list. The developer takes the current stable release
  and writes the real version; no "latest".
- Do not edit the SVG geometry. Developer may not change colours in the files.

Icon map (action key → Lucide icon name = file stem). Names are the Lucide names; if one
is missing in the chosen release, use the closest Lucide icon and record it in SOURCE.txt.

| action key | icon | action key | icon |
|---|---|---|---|
| open | folder-open | undo | undo-2 |
| save | save | redo | redo-2 |
| save.as | save-all | find | search |
| share | share-2 | find_next | chevron-down |
| form.flatten | layers | find_previous | chevron-up |
| quit | log-out | settings | settings |
| zoom_in | zoom-in | thumbnails | panel-left |
| zoom_out | zoom-out | larger_thumbnails | square-plus |
| fit_width | move-horizontal | smaller_thumbnails | square-minus |
| fit_page | maximize | dark_pages | moon |
| tool.text | type | form.highlight | text-cursor-input |
| tool.date | calendar | form.next | arrow-down |
| tool.check | check | form.prev | arrow-up |
| tool.cross | x | page.left | rotate-ccw |
| tool.whiteout | eraser | page.right | rotate-cw |
| library.manage | contact | page.delete | trash-2 |
| (Signature button) | signature | | |

Any action registered in `window.actions` that is missing from this map is a bug (test).

### 2. New `pdf_signer/ui/icons.py` (the icon module, ≤ 300 lines)
Pure icon logic, no knowledge of windows:
- `ICON_FILES: dict[str, str]` — action key → file stem (the table above).
- `ICON_DIR: Path`.
- `load_svg(name: str) -> bytes` — reads `ICON_DIR / f"{name}.svg"`; `FileNotFoundError`
  propagates (a missing bundled file is a packaging bug, tests catch it).
- `class IconColors(NamedTuple)`: `normal`, `disabled`, `selected` (`QColor`), and
  `IconColors.from_palette(palette: QPalette)`: normal = `WindowText`, disabled =
  `Disabled`/`WindowText`, selected = `HighlightedText`. (The app palette already defines
  all three for light and dark in `themes.py`; icons therefore are never black on dark.)
- `class SvgIconEngine(QIconEngine)`: holds the SVG bytes and an `IconColors`.
  `pixmap(size, mode, state)` and `paint(painter, rect, mode, state)`:
  choose colour by mode (`Disabled` → disabled, `Selected`/`Active` → selected,
  else normal); replace `currentColor` in the SVG text with that colour as `#rrggbb`
  (+ alpha via painter opacity not needed); render with `QSvgRenderer` into a transparent
  `QImage` of the requested pixel size (`size`, already multiplied by the device pixel
  ratio by Qt), return `QPixmap`. `clone()`, `actualSize()` returned correctly.
  Rendering at the real pixel size is what makes it sharp on HiDPI (vector, no scaling
  of a small raster). Cache by `(name, colour, size)` in a small dict per engine.
- `make_icon(key: str, colors: IconColors) -> QIcon` — `QIcon(SvgIconEngine(...))`.
  Unknown key → `KeyError`.

### 3. New `pdf_signer/ui/toolbar_style.py` (≤ 300 lines)
`class ToolbarStyle(QObject)` — owns everything that depends on settings/theme:
- `__init__(window)`: stores window; installs itself as an event filter on
  `QApplication.instance()` to catch `QEvent.Type.ApplicationPaletteChange`; connects
  `window.toolbar.toolButtonStyleChanged` to a slot that copies the style to the Signature
  `QToolButton` (widgets added with `addWidget` do not follow the toolbar by themselves).
- `apply()`: map `window.settings.toolbar_style` to `Qt.ToolButtonStyle` and call
  `window.toolbar.setToolButtonStyle(...)`:
  `"icons"` → `ToolButtonIconOnly`, `"icons_text"` → `ToolButtonTextUnderIcon`,
  `"text"` → `ToolButtonTextOnly`. Unknown value → treat as `"icons"` (settings loader
  already rejects it, this is a second guard).
- `refresh()`: (a) rebuild colours from `QApplication.palette()`; (b) for every
  `key, action in window.actions.items()` call `action.setIcon(make_icon(key, colors))`
  (one loop = the one place where actions get icons); (c) set the Signature button icon
  (`signature`) via `window.editing.signature_menu.button.setIcon(...)`; (d) tooltips
  (below); (e) call `apply()`.
- Tooltips: for each action, `name = action.text()` with `&`, trailing `…` and ` ▾`
  removed; `shortcut = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)`
  (first shortcut); tooltip = `name` + (` (shortcut)` if any); if `action.statusTip()` is
  non-empty append `"\n" + statusTip` (this keeps the whiteout description). Same for the
  Signature button: `tr("tool.signature")`. Tooltip is set in every style, not only in
  icons-only. Since it reads `action.text()`, it must run after the texts are set — hence
  the hook at the end of `retranslate`.
- `eventFilter`: on `ApplicationPaletteChange` call `refresh()` (this recolours icons live
  when the user switches light/dark/system, including OS changes). Return `False` so other
  filters still see the event. `refresh()` does not change the palette, so no loop.
- Compact widgets: the zoom label gets a fixed minimum width for "9999%" text width so the
  toolbar does not jump; size spin and colour combo are unchanged. They must not make the
  toolbar wider than today. If the window is narrower than the toolbar, Qt's built-in
  overflow "»" button handles it (no custom code).

### 4. `settings.py`
New field `toolbar_style: str = "icons"` and a check
`"toolbar_style": lambda v: v in ("icons", "icons_text", "text")` in `Settings.load`.
Old files without the key load with the default, so no migration and no `version` bump.
Invalid value → existing "broken" path (backup `.bad`, default kept), same as `theme`.
Saved automatically by `save()` (it dumps all fields).

### 5. `ui/settings_dialog.py`
New row after the theme row: label `tr("toolbar_style")` + `QComboBox` with data
`"icons"`, `"icons_text"`, `"text"` (items translated), wired like `theme`:
`currentIndexChanged → update_settings`, `update_settings` sets
`settings.toolbar_style`, filled in `retranslate` like the other combos (add it to the
existing tuple loop). Keep the file ≤ 300 lines (now 101).

### 6. `ui/main_window.py` (few lines only, stay ≤ 300)
- annotation `toolbar_style: ToolbarStyle`; it needs `window.editing`, so construct it
  after `self.editing = Editing(self)` and `ConvertActions` in `__init__`, before
  `translator.changed.connect(self.retranslate)`:
  `self.toolbar_style = ToolbarStyle(self)`.
- last line of `retranslate`: `self.toolbar_style.refresh()` (retranslate also runs on
  language change, so tooltips follow the language).
- in `apply_settings` (after `apply_theme`): `self.toolbar_style.apply()`.
If the file would exceed 300 lines, the developer moves an unrelated small method out
(e.g. drag/drop wrappers) rather than compress code; behaviour must not change.
Note `retranslate` is first called at the end of `__init__`; `refresh()` therefore also
does the first icon assignment.

### 7. `app.py`
`QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontShowIconsInMenus, False)`
before creating the `QApplication` (macOS hides menu icons by default; Linux/Windows
already show them). Menu items share the action's icon automatically, so no per-menu code.

### 8. Strings (`strings/en.py`, `strings/ru.py`, same keys)
| key | en | ru |
|---|---|---|
| `toolbar_style` | Toolbar style | Вид панели |
| `toolbar_style_icons` | Icons only | Только значки |
| `toolbar_style_icons_text` | Icons and text | Значки и подписи |
| `toolbar_style_text` | Text only | Только текст |

No other strings (tooltips reuse existing action texts).

### 9. Addendum (user decision, round 1): hover colour, toolbar vs menu
Problem: Qt paints a hovered toolbar button and a highlighted menu row both with
`QIcon.Mode.Active`, so the mode alone cannot tell them apart. With `Active` → `selected`
(current `ui/icons.py:94`) a hovered toolbar icon turns white on a light button. The user
decided: toolbar hover keeps the normal foreground colour; only a highlighted menu row
uses the highlighted foreground (white on blue).

Mechanism: two colour sets, one per path.
- `SvgIconEngine` gets a parameter `menu: bool = False` (kept by `clone()`).
  `_color(mode)`: `Disabled` → disabled; `Selected` → selected; `Active` → selected only
  when `menu` is true, otherwise normal; anything else → normal. `make_icon(key, colors,
  menu=False)` passes it through. The default (`menu=False`) is the toolbar icon and is
  what `ToolbarStyle.refresh()` assigns to every action, as today.
- `ToolbarStyle` makes menu rows follow the highlight: for every `QMenu` reachable from
  `window.menuBar()` (recursively through submenus, and the Signature button menu if it
  holds icon actions), connect `QMenu.hovered(action)` once. On `hovered(action)`: restore
  the previously hovered action to its toolbar icon, then, if the action has a key in
  `window.actions` (reverse lookup), set `make_icon(key, colors, menu=True)` on it.
  On `QMenu.aboutToHide`: restore the last hovered action. `refresh()` also resets this
  state (all actions get toolbar icons again). While a menu is open no toolbar button is
  hovered, so the temporary menu icon is never seen on the toolbar (in `Normal` mode both
  engines give the normal colour).
- Disabled actions: unchanged (`disabled` colour in both sets).
- Fallback if `hovered` is unreliable on some Qt build: the developer may instead use a
  per-menu `QProxyStyle` that draws the icon itself; the tests below must still pass.
  Anything else (changing the palette, second action objects) is not allowed.

Tests (add to `tests/test_icons.py`, no `show()` of the main window needed):
a. Engine, light palette: `make_icon(key, colors)` pixmap in `Mode.Active` has the same
   pixels as in `Mode.Normal` (dark, mean luminance < 128); `Mode.Selected` is the
   `selected` colour.
b. Engine, `menu=True`: `Mode.Active` pixmap equals the `selected` colour pixmap (opaque
   pixels are the `HighlightedText` colour), and differs from `Mode.Normal`.
c. Toolbar hover: with theme light, grab/render `action.icon()` as a toolbar button would
   (`pixmap(24, 24, QIcon.Mode.Active)`): opaque pixels dark. Also, after
   `toolbar_style.refresh()`, no action's icon is a menu icon.
d. Menu highlight: build the File menu, emit `menu.hovered` with an action (or
   `QTest` mouse move over the row); that action's icon in `Mode.Active` is the highlighted
   colour; emit `aboutToHide` (or hover another action): it is back to the toolbar icon
   (Active pixels dark again).

## Interfaces (summary)
- `Settings.toolbar_style: str` ∈ {`"icons"`,`"icons_text"`,`"text"`}, default `"icons"`.
- `ui.icons`: `ICON_FILES`, `ICON_DIR`, `load_svg`, `IconColors`, `SvgIconEngine`, `make_icon`.
- `ui.toolbar_style.ToolbarStyle`: `apply()`, `refresh()`, event filter.
- Errors: unknown action key in `make_icon` → `KeyError`; missing file → `FileNotFoundError`;
  invalid SVG → `QSvgRenderer.isValid()` false → raise `ValueError(name)` in the engine
  constructor (so the failure is at startup/in tests, never a silently empty icon).

## Behaviour on failure
- Missing/invalid icon file: exception at the first `refresh()` (startup) — a packaging bug
  must be loud, not a blank toolbar. Tests make sure it cannot happen in a good build.
- Invalid `toolbar_style` in `settings.json`: file is backed up as `.bad`, default
  `"icons"` used; the rest of the settings are kept (existing loader behaviour).
- Settings save failure: existing `save_settings` logging, unchanged.
- Repeating `apply()`/`refresh()` any number of times gives the same result (idempotent;
  they only set properties).

## Tests (tester; new file `tests/test_icons.py` plus additions)
1. Every icon file in `ICON_FILES` exists, is valid SVG (`QSvgRenderer.isValid()`), and
   contains `currentColor`; no stray `.svg` in the folder that is not in the map
   (only icons actually used). `LICENSE.txt` and `SOURCE.txt` exist; `SOURCE.txt`
   names a version; licence text contains "ISC".
2. After building a `MainWindow`: every key in `window.actions` is in `ICON_FILES`, and
   every action and the Signature button has `not icon().isNull()`. Every toolbar
   action (iterate `toolbar.actions()` that are not separators/widget actions) has an icon.
3. Setting: default `"icons"`; each of the three values sets
   `toolbar.toolButtonStyle()` to IconOnly / TextUnderIcon / TextOnly immediately after
   `apply_settings` (via the dialog combo, no restart); the Signature button follows;
   the value is written to the settings file and reloaded; old file without the key loads
   `"icons"`; an invalid value gives `"icons"` and a `.bad` backup.
4. Tooltips: with language `en` and `ru`, each action's tooltip contains the translated
   name (without `&`) and, when it has a shortcut, its native text; whiteout tooltip also
   contains its description; changing language updates tooltips.
5. Theme: set theme `light`, render `action.icon().pixmap(24, 24)`; set `dark`, render
   again. The two images differ; the dark one's opaque pixels are light (mean luminance
   above 128) and the light one's are dark (below 128). Disabled mode pixmap differs
   from the normal one (lower contrast colour). Do it without `show()`; process events so
   the palette-change event is delivered.
6. HiDPI: `icon.pixmap(QSize(24, 24), 2.0)` is 48×48 with devicePixelRatio 2 and equals,
   within a small tolerance, a direct `QSvgRenderer` render at 48 px (i.e. rendered from
   the vector, not upscaled).
7. Wheel: build with `python -m pip wheel . --no-deps --no-build-isolation -w <tmp>`
   and check that the zip lists every file under `resources/icons/` including
   `LICENSE.txt`. (Skip with a clear reason only if the build tool is unavailable offline,
   and say so in notes.)
8. i18n parity test passes with the four new keys; `tr()` literal keys all exist.
9. No regression: `tests/test_file_size.py`, the whole suite, `ruff check`, `ruff format
   --check`, `mypy` (gate from `docs/python-guidelines.md`) are clean.

Live check by the user (KDE/Wayland, HiDPI): all three toolbar styles switch at once from
Settings; switch light / dark / system live and see icons recolour; icons sharp; hover
tooltips show name + key; File/Edit/View/Page menus show icons; disabled actions (no
document) look dimmed; nothing is cut off at the normal window width (1100 px) in
icons-only mode; the Signature button still opens the thumbnail menu.

## Risks
- `QIconEngine` subclassing from Python: PySide6 supports it, but if `pixmap`/`paint` is
  not called as expected on some Qt build, fallback allowed: a `QIcon` with
  `addPixmap` for sizes 16/20/24/32/48/64 per mode (Normal, Disabled, Selected) rendered
  from the SVG at `size × devicePixelRatio`. Test 6 must still pass.
- Icon cache keyed by colour: switching themes builds new engines through `refresh()`, so
  stale pixmaps cannot be shown. Palette-change event may arrive twice; harmless.
- Lucide release version and a few icon names may differ (e.g. `signature`, `panel-left`
  exist in recent releases); developer verifies each file exists in the pinned release.
- Icons-and-text mode is wider; relies on the Qt overflow button on narrow windows.
- macOS menus are native; icons there depend on the attribute in `app.py`. Not checked
  here (item 10).

## Ask first
Developer must stop with `needs_human` before: adding any dependency (the icons are plain
files; QtSvg is already installed); bumping `Settings.version` or renaming/removing a
setting; changing `pyproject.toml` build/package data beyond what the wheel test shows to
be necessary; changing CI; using an icon from a second set or a licence other than
ISC/MIT.

## Steps
1. Resources: add the used Lucide SVGs, `LICENSE.txt`, `SOURCE.txt` (with the real version).
   `ui/icons.py` with the map, engine and `make_icon`; tests 1, 5 (colour part), 6, 7.
2. `Settings.toolbar_style` + loader check + strings (4 keys, ru/en) + settings dialog
   row; tests 3 (settings part) and 8.
3. `ui/toolbar_style.py`, the hooks in `main_window.py` and `app.py`; icons on all actions
   and the Signature button, style switching, live recolouring, tooltips; tests 2, 3
   (toolbar part), 4, 5 (live switch). Run the whole gate.
