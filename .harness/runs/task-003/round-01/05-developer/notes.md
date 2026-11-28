# Task 003 round 1 developer notes

## Read

- Read the architect, developer and human handoffs and the human notes for both checkpoints. The second human checkpoint approved the menu fix, the three pending decisions and scan work.
- Read `docs/design/task-003.md`, the specified sections of `docs/design.md` and `docs/architecture.md`, the menu, thumbnail, library, placement, scan source and image helpers, and the related tests.

## Changed

- `ui/signature_menu.py` now gives each Qt menu row a content-sized widget with separate title and kind labels, a DPR-aware thumbnail, and a right-aligned hotkey. Long Cyrillic titles elide with a tooltip. Mouse hover, press and release and menu arrow/Enter navigation work with the same action. The old flat QPushButton used its style's single-line height. The regression measured 25 logical pixels for a 40-pixel thumbnail at DPR 1.5 before the fix.
- `core/overlay.py` and `ui/signature_tool.py` accept the full library ID length. Very tall initials start at 12 pt when the page can fit their proportional height. A placement test using a 42-character ID and a 600 × 4000 PNG failed before the change and now places at 12 × 80 pt.
- `library/from_scan.py`, `library/imaging.py`, and `ui/scan_{dialog,view,preview}.py` add sheet selection, signed angle correction, automatic and adjustable background removal, ink choice, two previews and repeated cutouts. The implementation samples brightness on opposite sides of strokes with Qt composition, using the alternative method allowed by the design. Sheets stay in memory. `ui/library_dialog.py` opens the scan dialog and both catalogues supply its text. `docs/design/task-003.md` records the user's approved signed correction at the two angle references.
- Added `tests/scan_factory.py`, `tests/test_from_scan.py` and `tests/test_scan_ui.py`. Extended `tests/test_signature_ui.py` for the menu and placement, and `tests/test_signature_bake.py` to bake scan PNGs through the same checks as typed PNGs.

## Verification

- `QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=1 /tmp/claude-1000/v/bin/python -m pytest -q` with isolated HOME and XDG directories gave **170 passed in 22.65 s**. File-size and translation tests passed. The inherited POSIX skip guard applies only where POSIX mode bits do not exist. It did not skip on this run.
- `QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=1.5 /tmp/claude-1000/v/bin/python -m pytest -q tests/test_signature_ui.py` gave **7 passed**. The geometry and pixel probes check both text lines and a long Cyrillic label. The thumbnail probes cover light and dark themes.
- `PIP_NO_INDEX=1 PIP_FIND_LINKS=/tmp/pdf-signer-round2.eaaluG/wheelhouse /tmp/claude-1000/v/bin/python -m pip wheel . --no-deps --wheel-dir "$BUILD_DIR"` built successfully. Installed the wheel into a temporary directory and ran `test_hand_fonts.py` and `test_scan_source.py` against the installed tree from /tmp with `--import-mode=importlib`. **7 passed**.
- `git diff --check` and `python -m compileall -q pdf_signer tests` passed. Source checks found the library path components in `paths.py` only and no application `print(`, `urllib` or `QtNetwork`. The project specifies no formatter or linter command.
- Across eight synthetic cutouts at Auto, 99.33–100% of core ink samples had alpha ≥128. All sampled pixels more than three pixels from the truth mask were transparent. On a 900 × 400 source selection the cutout build took 22.56 ms and cached threshold and crop took 3.16–3.95 ms across the slider range.
- Reopened scan bakes retained full PNG dimensions, a soft mask, the displayed rectangle within 2 pt and the original background away from the strokes. At 4× zoom the mean absolute RGB difference from the reference was 0.797–1.087 on a scale of 0–255, below the bound of 3.

| Bundled font | Cyrillic glyphs verified from font file |
|---|---:|
| Marck Script | 66/66 |
| Bad Script | 66/66 |
| Caveat | 66/66 |
| Great Vibes | 66/66 |
| Dancing Script | 0/66 |
| Allura | 0/66 |
| Alex Brush | 0/66 |
| Sacramento | 0/66 |

## Design conflicts settled

- The human decision resolves the angle contradiction at `docs/design/task-003.md:238` and the scan test specification. The signed correction applies directly, so −4° corrects clockwise +4°.
- The human decision resolves the ID mismatch between `docs/design/task-003.md:77` and `:148` and the initial-size mismatch between `:305` and `:350`. The placement regression covers both.
- The PNG size limits at `docs/design/task-003.md:111` and the scan aspect preservation requirement can make an extremely narrow crop impossible to store at the minimum width. The dialog gives a translated error and keeps the sheet and selection. The regression verifies rejection without changing the source.

## Pending live check after reviews

- On KDE/Wayland HiDPI, open the Signature menu with ordinary and long Cyrillic labels. Check both lines, the thumbnail and hotkey alignment. Use arrows and Enter, then place with the mouse.
- Create typed and real-scan signatures and initials for both people. Try several Latin and Cyrillic fonts, four cutouts from one signed sheet, a skewed or shadowed photo, both previews and a reassigned hotkey. Restart and confirm the library persisted.
- Sign the CV and PDF form, including a 90° page, move and resize, undo, then save and reopen in Okular and Firefox. Check transparency, print sharpness and final position. The automated run used synthetic sheets and PDFs. The final real-document and desktop checks belong to the user after reviews.

## Noticed, not touched

- No unrelated changes.
