# Task 002 round 2 developer

## Read

- Product and architecture requirements, the approved task design, both round 1 human decisions, the earlier thumbnail diagnosis and the security handoff. Inspected the bake, atomic writer, Save and Save As entry points, and the existing redaction and password tests.

## Changes and causes

- `pdf_signer/core/bake.py` now checks that original image streams affected by whiteout disappear from the serialized PDF after garbage collection. MuPDF blanks an occurrence by making a replacement image, so another reference can keep the original bitmap recoverable even when it is clipped out of view. The new English and Russian messages explain the save failure. `tests/test_adversarial_bake.py` checks rendered pages and decoded image objects, with a control where the shared-reference page is deleted.
- `pdf_signer/core/fsutil.py` keeps the tempfile private during writing and verification, then applies the destination mode before replacement. `pdf_signer/core/save.py` and `pdf_signer/ui/save_actions.py` request POSIX mode `0600` for output derived from an encrypted PDF. `tests/test_password_pdf.py` checks verification failure, unchanged target and mode, temp cleanup, retry, and destination mode for Save and Save As with both password and permission-only PDFs.
- The round 1 thumbnail probe traced the tiny thumbnail to IconMode's cached uniform item size. At DPR 1.5 the old delegate held a 20 × 17 logical-pixel rectangle in a 404 px viewport, even with the grid removed and the pixmap DPR tag changed. Turning off uniform item sizing let the rectangle grow when the asynchronous icon arrived. The existing ListMode delegate reserves the full row and paints the raster directly. The user approved thumbnails live in round 1, step 04.

## Commands and results

- `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q tests/test_adversarial_bake.py tests/test_password_pdf.py -k 'original_shared_bitmap or plaintext_staging'` initially returned **3 failed, 1 passed, 8 deselected**. After the fixes it returned **4 passed, 8 deselected**. The permission-only staging cases were then added.
- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -p no:cacheprovider` returned **91 passed in 7.20s**, including the thumbnail pixel, file-size and string checks.
- Setuptools `build_wheel("dist")` from a temporary source copy built and verified **pdf_signer-0.1.0-py3-none-any.whl** with the bundled font and licence in the archive.
- `git diff --check` passed. The repository specifies no formatter or linter command. Ruff and Black were absent from PATH. Live KDE/Wayland CV editing and saving were not run in this round.

## Design conflicts settled

- Task design lines 208–210 specify preserving uncovered image pixels. If a retained original stream defeats whiteout, saving now fails with a localized error before any target write. This preserves the other image occurrences and unsaved work.
- Architecture lines 280–285 specify mode inheritance for overwrites. Task design lines 405–407 specify removing PDF encryption. The previous destination mode remains applicable to ordinary saves. Decrypted output uses mode `0600` because inheriting mode `0644` would expose the new plaintext to other accounts.

## Review focus

Check that the refusal preserves unsaved edits and target bytes for a whiteout over a shared bitmap. Check both encrypted save routes with an existing destination in a traversable directory.

## Noticed, not touched

- The round 1 security report identified pre-existing whitespace in the bundled font licence. The licence was outside this round's fixes.
