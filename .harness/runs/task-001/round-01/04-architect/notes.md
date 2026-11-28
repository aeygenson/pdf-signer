# Task 001 · Architect review · Round 1

## Read
- docs/design/task-001.md, the developer's notes and handoff, the user's approval notes.
- tests/test_document.py, tests/test_viewer.py (part), uninstall.sh, pyproject.toml, line counts of all .py files.

## Checked against the design
- Every Python file is under 300 lines. The largest is main_window.py at 242 lines.
- Pins match the user's additions: PySide6-Essentials==6.12.0 and PyMuPDF==2.2. Dependencies are only the two direct ones, plus pytest and pytest-qt in dev.
- Tests cover every design item I looked at:
  - Geometry for 0/90/180/270 and cropbox, plus the round trip.
  - Search on rotated pages, Cyrillic case, and the no-hit case.
  - Invalid, empty and missing files raise `PdfOpenError`.
  - Encrypted PDFs: refused only when a user password is set; permission-restricted PDFs open.
  - Theme switching and dark pages, with the file bytes unchanged.
  - Lazy rendering on 120 pages, by counting render calls.
  - A failed open keeps the current document.
- The remaining test files exist (settings, i18n, file size). I did not read their contents.
- uninstall.sh asks before deleting the library and settings, and keeps them when there is no tty.
- The `__main__.py` "skipped test" flag is just the 3-line entry point. It is not a weakened check.

## Not run
- I had no shell in this step, so I did not run pytest or the install/uninstall scripts myself. The results are the developer's claims (21 passed; temp-HOME install twice, then uninstall). The tester should rerun them.
- I did not read install.sh, THIRD_PARTY.md, the .desktop file, or the remaining UI modules (page_view, render_queue, thumbnails, search_bar, settings_dialog).

## Open for the tester
- Rerun the full pytest suite headless and the temp-HOME install/uninstall.
- Real KDE/Wayland and HiDPI checks stay with the user.

Verdict: approved, with the limits above.
