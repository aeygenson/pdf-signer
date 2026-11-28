PDF Signer, task 2 of 7: thumbnails fix first, then editing on top of the page, saving, page operations and password PDFs (docs/design.md section 10, item 2).

Source of truth: docs/design.md (Russian; sections 3.2-3.6, 3.5a, 5, 8, 8a, 9) and docs/architecture.md (sections 2, 3, 8, 11). Task 1 is done; build on it, do not restructure it. The user asked for quality over speed: one careful step at a time.

## Part 0 (first, before anything else): thumbnails are painted tiny
The user checked task 1 live on KDE/Wayland (HiDPI): the side panel resizes and hides correctly, but the page thumbnails stay very small whatever the panel width.
Reproduced headless (QT_QPA_PLATFORM=offscreen, QT_SCALE_FACTOR=1.5, the user's 3-page A4 CV): with the panel at 420 px, `view.iconSize()` is 380x380, `gridSize()` 404x412 and the cached pixmap is 404x570 px, yet `MainWindow.grab()` shows NO page image in the panel - only a ~20 px highlight mark at the left edge. So the size settings change, but what is painted does not. Earlier tests only asserted iconSize/gridSize numbers, which is why they passed.
Required:
- Find and fix the real cause (for example the QListView IconMode/QIcon painting path, pixmap devicePixelRatio tagging, item size hints or layout), and fix the class: thumbnails must be painted at the requested size at any panel width, zoom, device pixel ratio (1, 1.5, 2) and after resizing, hiding/showing and Ctrl+wheel.
- A thumbnail keeps the page's aspect ratio, is centred in its cell, with the page number under it and the current page highlighted.
- Test on PIXELS, not numbers: grab the panel offscreen at dpr 1 and 1.5 for at least two panel widths and assert the non-background area of the first thumbnail is close to the expected size (for example its height within 10% of the requested edge for a portrait page) and grows when the panel widens.
- Record in notes.md how the cause was found.

## Part 1: elements on top of the page (design 3.3)
Tools: Text (click and type; size; black or dark blue; Latin and Cyrillic), Date (default format YYYY-MM-DD; presets DD.MM.YYYY, MM/DD/YYYY, "28 ноября 2026", "November 28, 2026", and a custom pattern with preview in settings), check mark and cross, Whiteout rectangle.
All items: select, move, resize from a corner, Delete removes, Ctrl+Z / Ctrl+Shift+Z undo/redo, double click edits text. Models in canonical page space (architecture section 3 and 8); correct on rotated pages and at any zoom.
Bundle one Unicode font for overlay text (DejaVu Sans or Noto Sans, licence in THIRD_PARTY.md); no system font lookup.
Toolbar buttons only for tools that work (no placeholders for signatures).

## Part 2: saving (design 3.5, architecture section 8)
Save as (default name `<name>_signed.pdf`, never writes the source path) and Save (overwrite after a confirmation). Items are baked into the page content: text with the embedded font, whiteout drawn before text. Atomic write in the same directory, re-open to verify before replacing. Unsaved-changes prompt on close, on opening another file and on dropping a file. A document without a path (task 5 will produce those) goes straight to Save as.

## Part 3: page operations (design 3.6)
Rotate a page 90 degrees left/right and delete a page from the menu and the thumbnail context menu, also for several selected thumbnails. Confirmation before deleting a page that has unsaved items. Undoable before saving. Items already placed keep their place on the page content after rotation. Saved to the file.

## Part 4: password-protected PDFs (design 3.5a)
Ask for the password when a PDF needs one; wrong password asks again; Cancel keeps the previous document. Never store the password (settings, recent files, logs). Saving writes a normal PDF with no password and no permission restrictions. Permission-only PDFs (no open password) open without a prompt and save without restrictions.

## Rules
- No .py file over 300 lines (tests/test_file_size.py); split by responsibility.
- Cross-platform rule (architecture section 11): nothing Linux-only outside paths.py and packaging/.
- All new strings in ru and en.
- Out of scope: signatures and initials (task 3), form fields (task 4), Word/LibreOffice (task 5), Windows/macOS packaging (task 6).

## Acceptance
- Part 0 pixel tests pass; the user re-checks thumbnails live.
- Generated PDFs: add text (Latin and Cyrillic), a date, a check mark, a cross and a whiteout on an unrotated page and on a 90-degree page; save; re-open with PyMuPDF and assert each text is present at the expected position (word bounding boxes within 2 pt), the whiteout covers the original text, and fonts are embedded.
- Save as leaves the source bytes unchanged; a failure during save (simulated) leaves the target unchanged and no stray file except the documented temp name.
- Rotate and delete pages, save, re-open: page count and rotations match.
- Encrypted sample (AES-256, user password) generated in tests: wrong then right password; saved file has needs_pass False and no encryption; permission-only sample opens without a prompt.
- Undo/redo for every item operation.
- Report real commands and outputs; nothing claimed that was not run. The user will check on KDE/Wayland with his CV.
