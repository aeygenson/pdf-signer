# Task 003 final review (architect, round 2)

**Approved, sent to you for the live check.**

Checked against docs/design/task-003.md and your round-2 decisions: the storage ancestor checks (settings dir too), the bounded scan input, the HEIC/AVIF codecs (the two pinned deps you authorized) and the whitespace cleanup are all in place. Security and tester report 227 tests passing on Linux; I did not rerun them.

## Left open (not a gap against the design)
- Security's medium finding at `pdf_signer/settings.py:57`: `settings.json` is read with plain `read_text`, so a FIFO or symlink at that leaf could block startup. The loader is task-1 code, and the finding needs a malformed local restore. Your decision covered the settings *directory*, which is done. Suggest a small follow-up task for it.
- 8 fonts are bundled, at the low end of the 8-10 asked for.
- `pip-audit` was not available, so no automated dependency audit ran.

## What you check (live)
1. Create a typed signature and initials for "Я" and "Жена" (Latin and Cyrillic names; check the font list filters by glyph coverage).
2. Create a signature from a real scan or photo: drag a rectangle, straighten, adjust the threshold, check the preview on the checkerboard and on white. Cut several items from one sheet.
3. Place with the toolbar menu and hotkeys 1-4 on your CV and on a PDF form (including a rotated page). Move, resize, undo and redo.
4. Save and Save as, then open in Okular and Firefox. Check there is no white box, the position is correct, and the image is sharp when zoomed or printed.
5. Restart the app: the library, names and hotkeys should still be there.
