# task-001: skeleton and PDF viewer

Technical contract: `docs/architecture.md` (sections referenced as A§n). Product: `docs/design.md` 3.1, 3.7, 5, 6.

## Goal
The user can install the app, open a PDF (menu, drag and drop, command line, "Open with"), scroll a
continuous strip, zoom, use thumbnails, search with highlights and reopen recent files, in Russian or
English, light or dark, switched without restart.

## Out of scope
Overlay items, saving, forms, signature library, page rotate/delete, toolbar tool buttons (keep an empty
slot, no disabled or fake buttons), password-protected PDFs, printing, any network code.

## Changes
Create everything under A§2 marked task 1: `pyproject.toml`, `pdf_signer/` (`__main__`, `app`, `paths`,
`settings`, `i18n`, `strings/ru|en`, `themes`, `core/{document,geometry,search,render,fsutil}`,
`ui/{main_window,page_view,thumbnails,search_bar,settings_dialog,recent}`), `tests/`, `install.sh`,
`uninstall.sh`, `packaging/`, `THIRD_PARTY.md`, `.gitignore` (`.venv/`, `__pycache__/`, `.pytest_cache/`,
`*.egg-info/`). Build backend: setuptools. Package data includes `resources/`.

## Interfaces
Exactly as A§3 (`PageGeometry`), A§4 (`PdfDocument`, `PdfOpenError`, `SearchHit`), A§5 (`Settings`,
`settings.json`), A§6 (`tr`, `set_language`, `translator.changed`), A§7 (`apply_theme`), A§9 scripts.
CLI: `python -m pdf_signer [file.pdf]`; more than one argument: open the first; unreadable file: window opens
with an error box.
Menus: File (Open Ctrl+O, Recent, Quit Ctrl+Q), View (zoom in `Ctrl++`, out `Ctrl+-`, fit width, fit page,
thumbnails toggle, dark pages toggle), Edit (Find Ctrl+F, Find next F3, previous Shift+F3), Settings.
Search: case-insensitive, `page.search_for`, result limit 1000, Esc closes the bar and clears highlights.

## Behaviour on failure
- Bad/missing/encrypted/empty PDF: message box (translated), previous document stays. Never a traceback dialog.
- Broken settings: A§5 (defaults per field, `.bad` backup). Settings write failure: log and continue.
- Drop of non-PDF or several files: first `.pdf` wins, others ignored, non-PDF gives the error box.
- Opening the same file again just reloads it; no state is written to the PDF.
- `install.sh` twice gives the same result; failure midway leaves no launcher pointing at a missing venv
  (launcher and desktop file are written last).
- `uninstall.sh` without a tty keeps the library.

## Tests (headless, `QT_QPA_PLATFORM=offscreen`)
1. open PDF, page count; missing / non-PDF / zero-byte file raise `PdfOpenError`.
2. geometry: unrotated, 90, 180, 270, cropbox offset: display size equals PyMuPDF `page.rect`; round trip
   identity for points and rects; a known point maps to the expected corner for each rotation.
3. search: known word found on the right pages, rect lies inside the page and maps to the right display area on
   the rotated page; no hit gives an empty list; case-insensitive.
4. settings: missing file, empty, invalid JSON, wrong types, unknown enum, valid-partial; `.bad` created;
   save then load round trip; atomic save leaves no tmp file; recent files limit/dedup.
5. i18n: key sets equal, placeholders equal, every literal `tr("…")` key in source exists, plural helper for
   ru (1, 2, 5, 11, 21) and en, fallback for a missing key.
6. themes: switching light/dark/system changes `QApplication.palette()` window colour; dark pages option changes
   the rendered pixmap but not the document (file bytes unchanged).
7. lazy rendering: for a 120-page PDF only pages near the viewport are rendered after open (count the render calls).
8. install/uninstall in a temp HOME: listing of files after uninstall equals only the library and (if answered)
   settings; second install is idempotent. If `python3.14` or pip index access is unavailable, report that
   instead of claiming it.
9. file size: `tests/test_file_size.py` fails if any `.py` in `pdf_signer/` or `tests/` has more than 300
   lines (A§11); all task-1 files pass it.
Manual (developer records how): the app starts with a generated 120-page PDF and a rotated-page PDF,
search finds text (offscreen screenshot via `widget.grab()` is acceptable evidence).
User check: open a real PDF on Wayland/KDE, switch language and theme, Ctrl+wheel zoom on a HiDPI screen.

## Risks
- Smoothness on 120+ pages depends on lazy render + cache (A§4); the test counts renders.
- MuPDF is not thread-safe: all calls on the GUI thread; do not add worker threads.
- Wayland: no window position control; do not rely on it.
- `setColorScheme` needs Qt 6.8+: pinned PySide6 6.12 satisfies this.
- AGPL of PyMuPDF: personal use; the repo is AGPL-3.0.

## Ask first
Any dependency beyond PySide6 (Essentials), PyMuPDF, pytest, pytest-qt; changing the `settings.json` keys or
paths; Qt Linguist instead of dict translations; adding toolbar buttons; using worker threads.

## Steps
1. Skeleton: `pyproject.toml`, package, `__main__`, `paths`, `fsutil.atomic_write_bytes`, `.gitignore`,
   conftest with PDF generators; `pytest` passes with a trivial test; pins written from `.venv`.
2. `settings`, `i18n` + both string files, `themes` with tests.
3. `core/geometry`, `core/document`, `core/search` with tests (incl. rotation and cropbox).
4. UI: main window, page strip with lazy render and zoom, thumbnails, search bar, recent files, settings dialog,
   drag and drop, CLI argument; UI smoke tests.
5. `install.sh`, `uninstall.sh`, desktop file, icon; temp-HOME check; `THIRD_PARTY.md`; record manual checks.
