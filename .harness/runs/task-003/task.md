PDF Signer, task 3 of 7: signatures and initials - the library, typed signatures in handwriting fonts, signatures cut out of a scanned sheet, placing them on the page (docs/design.md section 3.4 and section 10 item 3).

This is the feature the whole app exists for: the user (and his wife) must be able to sign a finished PDF quickly and get a clean, correctly placed signature in the saved file. Quality over speed; one careful step at a time.

Source of truth: docs/design.md 3.4 (Russian; the user's requirements), 3.5, 5, 8, 8a; docs/architecture.md (section 2 table row "3 signature library", sections 3, 5, 8, 11). Tasks 1 and 2 are done and merged: build on the overlay model, undo stack, bake/save pipeline and settings; do not restructure them.

## What the user gets
1. Library of people: by default two, "Я" and "Жена" (names editable; more can be added). Each person has signatures and initials (usually one of each, several allowed; 10+ items in total, no hard limit).
2. Create a signature or initials in two ways (no mouse drawing - user decision):
   a. Typed: type a name in Latin or Cyrillic, pick a handwriting font with a live preview (like Adobe), colour dark blue or black. Bundle 8-10 Google Fonts handwriting fonts under SIL OFL, at least 4 with Cyrillic (candidates in design 3.4; verify Cyrillic coverage from the font files themselves, not from descriptions). If the name has Cyrillic, list only fonts that contain every needed glyph.
   b. From an image: a scan or photo of a sheet the user signed with a pen (PNG, JPG, TIFF, or a page of a PDF scan). Drag a rectangle around the signature on the sheet; rotate/straighten +-15 degrees; light paper, shadows and grey photo background become transparent (automatic threshold plus a slider); ink colour kept or forced to dark blue/black; auto-crop to the ink; preview on a checkerboard and on white. One sheet can be used several times (cut four items from one scan).
   Each item is stored as a transparent PNG, at least 600 px wide.
3. Placing: a "Signature" toolbar menu with thumbnails grouped by person, plus "Manage signatures..."; choose one and click on the page; it is a normal overlay item (move, resize with the aspect ratio kept, delete, undo/redo, correct on rotated pages). Hotkeys 1-4 by default (my signature, my initials, wife's signature, wife's initials), editable.
4. Saving: the signature is baked into the page as an image with transparency (no white box around it), sharp in print, works with Save / Save as from task 2.

## Rules
- Storage per design 5: data dir via paths.py only (cross-platform rule, architecture 11): library.json plus PNG files; dir 0700, files 0600 on POSIX; atomic writes (fsutil). A broken library.json must not crash the app or lose PNG files (same tolerance as settings).
- Never log signature images or full library paths.
- No new runtime dependency without asking (image processing with Qt/PyMuPDF; if you believe numpy or Pillow is needed, stop and ask).
- Fonts: OFL licence files bundled next to each font and listed in THIRD_PARTY.md. If the fonts cannot be downloaded from the official Google Fonts repository in your environment, stop with needs_human and say exactly which files are needed.
- No .py file over 300 lines; all strings in ru and en; nothing Linux-only outside paths.py and packaging.

## Acceptance (tests plus the user's live check)
- Typed: Latin and Cyrillic names render with each listed font, no missing-glyph boxes; font filtering by glyph coverage; output PNG transparent, at least 600 px wide, tightly cropped.
- From image: a generated "scanned sheet" (grey/off-white paper, slight rotation, blue and black ink strokes, a shadow gradient) - after selection, straightening and thresholding the background is transparent, ink pixels kept, crop tight; several items from one sheet.
- Library: create, rename, delete, reorder, hotkeys; survives restart; broken library.json handled; permissions on POSIX.
- Placing and saving: place my signature and my wife's initials on an unrotated and a 90-degree page, save, re-open: the image is present at the expected rectangle (2 pt), has an alpha/soft mask (no white box: the area around the ink renders as the original page), and is at least as sharp as the stored PNG.
- The user's live check: create both signatures (typed and from a real scan), sign his CV and a PDF form, save, open in Okular/Firefox.
