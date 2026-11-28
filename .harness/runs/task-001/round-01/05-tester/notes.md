# Tester, task-001 round 1

Verdict: approved.

## Ran
- Fresh venv with the pinned PySide6-Essentials 6.12.0 and PyMuPDF 2.2, plus pytest and pytest-qt (unpinned).
- `QT_QPA_PLATFORM=offscreen python -m pytest -q`: 21 passed on the developer's tests.
- I added `tests/test_geometry_literals.py`: 8 tests with hand-computed rotation values (0/90/180/270/360/-90, rect normalisation, bad rotation). Result: 29 passed in total.
- Mutation in a copy outside the project (the 90° mapping changed to `y, x`): 6 tests failed, including the new ones and the existing `test_search_on_rotated_and_cropped_pages`. I did not repeat the check for other conditions.
- App check through `pdf_signer.app.main()`, offscreen, with a temporary HOME:
  - 120-page PDF: 120 pages, 120 search hits for "Needle", 120 highlights.
  - Rotated page (90°): 1 hit, 1 highlight.
  - The settings file was created on first run.
- `install.sh` in a temporary HOME: exit code 0. It created the launcher, `.desktop` (MimeType=application/pdf, Icon), svg icon, venv and `mimeinfo.cache`.
- `uninstall.sh` with no TTY: it kept `library.json` and `signatures/`, and removed the launcher, desktop file, icon and venv. After I deleted the library by hand and ran it again, the HOME held only `.cache` (pip's cache) and `.rustup` (not from the scripts).

## Not run
- A real Wayland/KDE session. HiDPI sharpness was only checked by the developer's offscreen test.
- The "Delete the signature library?" prompt answered with y/N interactively. The prompt needs a TTY, so I only checked the no-TTY path.
- The scrolling feel of the 100+ page PDF.

## Observations (not rejecting)
- `pip install` leaves `~/.cache/pip`, which is outside design section 6. Adding `--no-cache-dir` to install.sh would avoid it.
- PyMuPDF 2.2 pulls in pymupdf-layout, pymupdf4llm, onnxruntime, numpy and others, so the venv is large. That is the dependency's own requirement, but THIRD_PARTY.md may not list these. Worth a check by the architect or security.
- `tests/test_viewer.py` has a `__main__`-less `pdf_signer/__main__.py` that no test covers. The harness flagged this as "test skipped"; it is a 1-line file, not a skipped test.
