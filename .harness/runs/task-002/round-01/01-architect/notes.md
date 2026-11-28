# task-002 architect, round 1: design

Design: `docs/design/task-002.md` (continued from the interrupted draft; I re-checked it against the code: `fsutil.atomic_write_bytes`, `PdfDocument` needs_pass check, `settings.date_format`, `tool_slot`, `THUMBNAIL_MIN/MAX`, file sizes).

Main decisions:
1. **Thumbnails (Part 0)**: stop using QIcon + IconMode + `gridSize`. Use `ListMode` with a custom `ThumbnailDelegate` that paints the pixmap itself (aspect kept, centred, number below, current page frame). The developer must first write a pixel test that FAILS on the old code, bisect, and record the proven cause here. Tests are pixel-based, per dpr (1, 1.5, 2) in subprocesses. Step 1 ends with a live check by you.
2. **Items**: stored in canonical page space per source page, with the page rotation at creation (`turn`) so they stay on the page content when the page is rotated. The same two conversion lines are used by the view and by the bake step. Text uses one bundled DejaVu Sans (embedded, no system fonts).
3. **Saving and pages**: the working document is never saved in place. Save = export bytes + bake items + `select(order)` into a copy, write atomically with a verify-before-replace hook. Rotate/delete are undoable (QUndoStack) until saved. Passwords are only used inside `PdfDocument.open`; saves always use no encryption.

Not run: nothing (architect role, no code or tests run). The design has 8 steps; the developer works one per round.

Points for you (defaults I chose, say if you disagree):
- Whiteout only covers; the original text stays in the file (real redaction is out of scope).
- DejaVu Sans is not SIL OFL; it is free to bundle and embed, licence file goes in `THIRD_PARTY.md`.
- The font is embedded in full (about 750 KB per saved file with text); subsetting needs a new dependency, so no.
- Tools are single-shot (back to Select after one item).
