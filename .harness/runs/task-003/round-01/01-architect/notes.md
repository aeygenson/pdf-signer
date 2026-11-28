# task-003 architect, round 1: design

Design: `docs/design/task-003.md` (also small edits in `docs/architecture.md`: fonts and library moved to task 3, module list for row 3).

Main decisions (please approve or veto):
1. **Typed signatures are rendered with PyMuPDF** (same engine as the glyph-coverage check, so no boxes on any OS); every stored PNG is "one constant ink colour + alpha plane". "Keep colour" = the dominant pen colour of the selection, so one cut-out item = one pen colour (no light halos, preview equals the saved file, only C-speed byte operations, no numpy).
2. **Library item is copied into the document's overlay model at placement** (`OverlayModel.images`), and baked with `insert_image` (PNG unchanged, soft mask, one image object per library item). New `Kind.SIGNATURE`; the toolbar tool loop is restricted so no extra "signature" tool button appears.
3. **Library**: `library.json` + `signatures/<id>.png`, ids made by the program (no path from user text), dir 0700 / files 0600, atomic writes, full tolerance table (broken JSON is renamed to `.bad`, orphan PNGs are adopted, never deleted).

Deviations from design.md that you should confirm:
- **Hotkeys are stored per library item** (`hotkey` in `library.json`, edited in the Manage dialog, keys 1-9 and 0), not in the settings dialog/`settings.json`. Defaults 1-4 by person and kind. Reason: no settings schema change.
- **One "Signature" menu** (signatures and initials of each person), not two toolbar buttons as in the design sketch; the task text asks for one menu.
- The sheet you scan is never copied into the library; only the cut-out PNGs are stored.

Not run: I have no shell in the architect role, so I could not check the network or the font files. The developer's first step downloads the fonts from the official Google Fonts repository and must stop with `needs_human` (listing the missing files) if that fails. Font file names in the design are from memory and must be confirmed. Whether Great Vibes and Dancing Script contain Cyrillic is decided from the files; a reserve list (Kaushan Script, Pacifico, Neucha, Comforter) is given in case fewer than 4 fonts pass.

Steps: 1 fonts, 2 typed render, 3 library store, 4 scan cut-out core, 5 signature overlay + bake, 6 placing UI + hotkeys, 7 typed and manage dialogs, 8 scan dialog, 9 finish. Live check by you is listed in design Tests §7 (after the final review).
