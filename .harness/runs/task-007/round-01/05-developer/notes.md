# Task 007 developer, round 1

## Read

Reviewed the approved task design, the relevant sections of the source design, the AcroForm architecture entry, all Python guidelines, both human decisions, and the previous developer handoff. Inspected the existing field reader, save and whiteout pipeline, undo stack, on-page overlays, and thumbnail cache.

## Changed

- Added the Qt-free form writer, appearance and font generation, field validation and rollback, and save-copy pruning and flattening. Added Qt undo commands and integrated form edits with the shared undo stack and existing modified title.
- Added in-page editors, form highlights, next and previous actions, a persisted highlight toggle, and translated notices. Form edits, undo, and redo invalidate the affected page rasters and thumbnails.
- Integrated both save modes with atomic save and signed-field warnings. Ordinary save fails with the approved translated error if whiteout would require rasterizing a page with widgets. The flattened copy bakes visible fields before overlays and removes covered values.
- Extended the generated regression tests. The repository's sample PDF and generator are available for the live check.

## Design conflicts settled

- `docs/design/task-007.md:70–72` calls for page selection before pruning. Pinned PyMuPDF 2.2 drops the AcroForm catalog entry during selection, even when retaining every page. `pdf_signer/core/forms_save.py:9` preserves the form and catalog script entries around selection, then prunes deleted-page widget references and the calculation order.
- `docs/design/task-007.md:158–159` keeps hidden widgets invisible, and the human decision requires exactly one selected widget in a radio group. A hidden member can share a radio selection. `pdf_signer/core/forms_write.py:111` changes only that member's group selection state when needed and preserves its hidden flags. Undo restores the exact previously selected xref, including a hidden member.
- `docs/design/task-007.md:194` uses MuPDF bake and requires matching renderings. The stored unsigned-signature appearance differs from the preview MuPDF draws on rotated pages. `pdf_signer/core/forms_save.py:93` captures that vector appearance on the flattened output copy. A pixel regression covers the rotated sample.
- Undo can restore the previously read empty value of a noneditable combo. The editor still validates new choices against its export values. This preserves the original choice and is covered by the offscreen choice-editor test.

## Font implementation

Standard fonts with WinAnsi encoding are used where the text fits Windows-1252. Other text uses the bundled DejaVu Sans as an Identity-H CID font. The writer embeds a fresh font resource for each transaction that needs it and references the resource in the appearance, field default appearance, and AcroForm resources. The save copy subsets embedded form fonts. Poppler extracted mixed Latin and Cyrillic from both save modes and reported the embedded DejaVu subset with a Unicode mapping.

## Verification

- `QT_QPA_PLATFORM=offscreen python -m pytest -q` — 318 passed.
- `ruff check pdf_signer tests` — passed.
- `ruff format --check pdf_signer tests` — 150 files already formatted.
- `mypy pdf_signer tests` — no issues in 150 files.
- `git diff --check` — passed.
- `python -m pip wheel --no-cache-dir --no-build-isolation --no-deps --wheel-dir "$pdf_signer_build_dir" .` — built `pdf_signer-0.1.0-py3-none-any.whl`.
- `pdftotext` returned the same mixed Latin and Cyrillic sample value from the ordinary and flattened outputs. `pdffonts` confirmed an embedded, subsetted CID TrueType font with a Unicode mapping in the ordinary output.

## Open live check

The KDE/Wayland session in Firefox and Okular is reserved for the user's live check. Open `examples/sample_form.pdf`, fill the text and choice fields and tab through the rotated page, save a copy, then open the copy in both viewers. Use File → Save flattened copy as… to check the appearance and removal of interactive fields.

## Noticed, not touched

No unrelated changes.
