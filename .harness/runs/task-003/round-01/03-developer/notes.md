# Task 003 round 1 developer notes

## Read

- The human decision in `round-01/02-human/notes.md` and its handoff.
- `docs/design.md` §§3.4, 3.5, 5, 8, 8a and 10. `docs/architecture.md` §§2, 3, 5, 8 and 11. The approved implementation design in `docs/design/task-003.md`.
- The existing overlay model, undo commands, page geometry, bake/whiteout and save pipeline, settings and translation code, and the tests that cover those entry points.

## Changed

- Added eight original Google Fonts files, their original OFL licences, glyph filtering, font notices in `THIRD_PARTY.md`, and the transparent PNG renderer in `pdf_signer/library/`.
- Added the signature library, permissions and atomic storage, people and item management, persisted hotkeys, the Type dialog, and the bilingual Signature menu.
- Connected signature placement to the existing overlays, resize, undo and save. The placed PNG is retained in the document model if the library item is deleted. The existing whiteout audit continues to run on both the normal and raster fallback paths.
- Added the independent scan sheet reader for PNG, JPEG, TIFF and PDF. Cutout processing is pending a design decision. The scan dialog is pending the human checkpoint.
- Added focused tests beside the earlier tests. The earlier toolbar assertion now enumerates all five existing tools explicitly, since the signature has its own menu. The injected bake failure still exercises the same failure path with the new keyword argument.

## Verification

- Baseline `QT_QPA_PLATFORM=offscreen /tmp/claude-1000/v/bin/python -m pytest -q` gave **126 passed**.
- Final `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /tmp/claude-1000/v/bin/python -m pytest -q`, with HOME, XDG_DATA_HOME and XDG_CONFIG_HOME in a fresh temporary directory, gave **160 passed in 19.28 s**. The environment provides Python 3.14.4, PyMuPDF 2.2, PySide6 Essentials 6.12.0, pytest 9.2.0 and pytest-qt 4.5.0.
- `PIP_NO_INDEX=1 PIP_FIND_LINKS=/tmp/pdf-signer-round2.eaaluG/wheelhouse /tmp/claude-1000/v/bin/python -m pip wheel . --no-deps --wheel-dir /tmp/task003-wheel-final` built the wheel. Installed it with `pip install --no-deps --target /tmp/task003-installed-final` and ran `tests/test_hand_fonts.py` from `/tmp` against that install with `--import-mode=importlib`. **2 passed**. The module file, font files and licences came from the installed tree.
- `git diff --check`, `python -m compileall -q pdf_signer tests`, the Python file-size tests and translation catalogue checks passed. Source scans found no `print(`, `urllib` or `QtNetwork` in application Python and found both library path components in `paths.py` only. The project specifies no formatter or linter command.
- Full Cyrillic coverage from each font file was 66/66 for Marck Script, Bad Script, Caveat and Great Vibes. Dancing Script, Allura, Alex Brush and Sacramento each had 0/66. All eight rendered the tested Latin names and initials. The four Cyrillic fonts rendered the tested Russian names and initials.
- The PDF corner-colour test proved `insert_image(rotate=item.turn)` for 0°, 90°, 180° and 270°. Reopened pages preserved native PNG dimensions and a soft mask. On five pages, including an offset crop box, the 4× mean absolute RGB differences against the Qt-scaled PNG were 0.6622, 1.6341, 0.6622, 1.6341 and 0.6622 on a 0–255 scale. The test bound is 3. Sampled pixels outside the ink matched the original page, including on a coloured background.
- The first text-render probe exposed that scaling the full scratch page exhausted the pixel budget on narrow glyphs. The high-resolution pass now rasterizes a padded ink clip. The mixed whiteout test exposed a local name collision between covered PDF image xrefs and the new PNG mapping. They now have distinct names. A byte-for-byte repeat-bake probe detected the existing regenerated PDF trailer ID. The test checks the resulting content through matching render digests.
- An intermediate UI run was interrupted after its tests reached teardown because the dirty-document prompt blocked offscreen. The fixture now suppresses the teardown prompt, and the final suite completed.

## Design conflicts settled

- `docs/design/task-003.md:105` assigns the library file paths to the store. The source-isolation test at line 441 and the task's explicit paths rule put path components in `paths.py`. The store calls those helpers, so the physical locations stay the same.
- `docs/design/task-003.md:149` specifies no empty person names. The dialog reports a translated error and keeps the library state. Store tests cover a name that becomes empty after removing control characters.
- `docs/design/task-003.md:179` treats an index above 2 MB as invalid. The write path refuses a mutation that would exceed the same byte limit, so it cannot write an index the next launch would reject. The limit applies to serialized bytes.

## Human checkpoint and open decisions

1. On KDE/Wayland, open the CV and create typed signatures and initials with test names in Latin and Cyrillic. Try both colours, assign items to both people, then restart to check persistence. Place a signature with the toolbar menu and initials with a hotkey. Move, resize and undo. Save As, then open the result in Okular and Firefox and check position, clean edges and transparency at high zoom. Repeat placement on a 90° page. The real CV, viewers and desktop check were not run in this session.
2. Confirm the scan straighten sign. `docs/design/task-003.md:238` says a sheet rotated clockwise by 4° takes an input of +4°, and the algorithm applies its inverse. The test at line 390 expects the same sheet to take −4°. Recommended decision is to use the signed correction directly, with −4° correcting +4°, and align the interface text with the test. Cutout alpha, sensitivity, ink recall and preview timing were not measured.
3. Align the library and overlay ID limits. The loader accepts IDs of 41 and 42 characters under `docs/design/task-003.md:148`, while overlays stop at 40 under line 77. The current UI retains those records and reports a translated error on placement. IDs created by the app have 18 characters. Recommended decision is to permit the full loader range in the overlay validator.
4. Define the initial size of very tall initials. `docs/design/task-003.md:305` caps the initial box at 60×40 pt. At the allowed PNG aspect of 600×4000, that gives a 6 pt width. Line 350 sets a 12 pt minimum. The current placement rejects widths below 12 pt. Recommended decision is to raise the initial width to 12 pt whenever the page can hold the proportional height.

## Noticed, not touched

- No unrelated changes. The regenerated PDF trailer ID is existing behavior in `pdf_signer/core/bake.py`. The test checks repeatable saved content.
