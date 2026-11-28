# Task 002, round 1, developer

## Read

- Approved task design in `docs/design/task-002.md`, product design §§3.2–3.6, 5, 8, 8а and 9, and architecture §§2, 3, 8 and 11.
- Round 1 architect, developer and human handoffs, including the approved KDE/Wayland thumbnail result and the requirements for real whiteout removal, multiline text and native font subsetting.
- Existing thumbnail delegate and probes, viewer, geometry, document, atomic writer, settings, translations, and build configuration.

## Changes and findings

- The earlier thumbnail bisect in `round-01/03-developer/notes.md` found that IconMode kept the uniform item rectangle at the label size after the asynchronous decoration arrived. At DPR 1.5 the rectangle stayed 20 × 17 logical pixels even when the delegate reported 276 × 382. Removing the grid or changing the pixmap DPR tag did not fix it. The ListMode delegate now reserves the full image cell and paints the DPR-tagged pixmap directly. This turn verified the existing fix without editing the delegate or its probe.
- `core/{fonts,datefmt,overlay,undo}.py` implement bundled Unicode typography, date presets and patterns, canonical item storage, and undoable changes. `ui/{overlay_items,overlay_geometry,overlay_interaction,text_editor,tools,editing,date_settings}.py`, `ui/page_view.py` and `ui/settings_dialog.py` connect the tools, gestures, inline editing and settings to the viewer. New messages are in both language dictionaries.
- `core/{document,search,pageops,bake,save,fsutil}.py` and `ui/{page_actions,save_actions,password_dialog,main_window}.py` implement page selection and commands, password retries, verification before atomic replacement, and reloading clean output. A regression test showed that a simulated failure on the second rotation could leave the first PDF page rotated while its cached geometry was unchanged. Rollback now restores the successfully changed pages.
- Baking temporarily sets the output copy's page rotation to zero so insert coordinates are cropbox-relative. Tests check extracted bboxes within 2 pt for all four rotations, including an offset cropbox, and check that rotated page operations preserve an existing item's canonical position.
- Whiteout uses redactions before overlays. It removes covered text, blanks covered image pixels, and removes fully covered vector paths. Vector paths that cross the boundary are retained under the white fill to preserve the portions outside the rectangle. Tests check text extraction, search, adjacent words, overlay ordering, rendered pixels, and pixels in the embedded replacement image.
- The local PyMuPDF 2.2 source exposes native `Document.subset_fonts(fallback=False)`. The four-page rotated and cropped probe produced 34,593 bytes and one shared embedded DejaVu subset. The acceptance fixture verifies one embedded subset and a file below 100,000 bytes. The bundled font and licence are listed in `THIRD_PARTY.md` and were checked in the built wheel.

## Commands and results

- `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q tests/test_thumbnail_pixels.py` → **5 passed in 5.27s**.
- `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q tests/test_bake_save.py::test_failed_multi_page_rotation_rolls_back --tb=short` → **1 failed in 0.06s** before the fix. Re-running that test without `--tb=short` after the fix → **1 passed in 0.03s**.
- `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q tests/test_password_pdf.py --tb=short` → **4 passed in 0.55s**.
- `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q tests/test_editing_ui.py --tb=short` → **9 passed in 0.53s**.
- Final `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q` → **81 passed in 6.74s**, including translations, line limits, thumbnail pixel probes and the PDF acceptance checks.
- `/home/alex/code/pdf-signer/.venv/bin/python` ran `setuptools.build_meta.build_wheel('dist')` on a temporary source copy and returned **pdf_signer-0.1.0-py3-none-any.whl**. A `ZipFile` check found both the nonempty font and licence in the wheel.
- `git diff --check` passed. The repository specifies no formatter or linter command and describes Ruff-style formatting as optional.

## Design conflicts settled

- `docs/design/task-002.md:268` specifies `overwrite=False` for Save As, while `docs/design/task-002.md:382` describes the confirmation path for replacing an existing different target. Save As keeps the stronger source-path and alias guard and requires dialog confirmation when replacing a different file. If adding `.pdf` changes the target to an existing file, the UI asks again for that actual target.
- `docs/design/task-002.md:208` specifies applying whiteout as redactions. PyMuPDF applies existing redaction annotations on the same page as well. The save is refused with a localized error if both occur on the same page. The existing annotations and working edits are preserved. A generated-PDF regression covers the refusal.
- `docs/architecture.md:282` and `docs/design/task-002.md:233` ask for directory fsync after the atomic replacement and guarantee a verified target is unchanged on write failure. All file writes, fsyncs on the temp file, verification, and directory opening must succeed before replace. If the directory fsync itself fails after replace, the writer logs a warning and keeps the already verified file. An error at that point cannot leave the previous target in place through atomic replacement alone.
- `docs/design/task-002.md:245–250` requires geometry to fit while preserving text and item anchor. If a new or edited text box cannot fit, the UI reports the space error and retains the draft for correction.

## Open and live checks

- The user's earlier live thumbnail check is recorded as approved. This turn did not run KDE/Wayland or open the user's CV in Okular or Firefox. On that CV, compare overlay placement, text size, rotation and whiteout before and after saving, and check the password/restricted-PDF workflow.

## Noticed, not touched

- None outside scope.
