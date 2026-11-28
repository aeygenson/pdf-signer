# Developer, round 2

## Read

- Product design section 3.3, task design and risks, Whiteout bake and save paths, translations, password and Whiteout tests.
- Earlier handoffs on retained images, shared forms and previews, and the superseding decision in round 2 step 17.

## Changed

- Updated the two design passages expressly authorized in step 17. They describe removal of covered text and images and the accepted exceptions for crossing vector outlines, longer metadata values and accessibility replacement text in page streams.
- Reused one localized sentence in the Whiteout tooltip, status tip and overwrite confirmation. The raster fallback prompt describes the 200 dpi conversion and loss of original-text search without a broad removal claim.
- The verifier, raster fallback decisions and tests were preserved. The existing password test's skip guard is for POSIX mode bits. The full Linux run reported zero skips.

## Ran

Commands below used `/home/alex/code/pdf-signer/.venv/bin/python` as Python.

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider tests/test_thumbnail_pixels.py` → 5 passed in 5.20s.
- `QT_QPA_PLATFORM=offscreen PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 python /tmp/task002-whiteout-copy-check.py` → initially failed because the English tooltip was just “Whiteout”. After the fix it passed for the tooltip, status tip and Save confirmation in both locales.
- The first full run exposed that appending the notice in the common question helper also changed the fallback prompt layout. Moved the notice into the overwrite-specific path and kept the existing fallback test assertions.
- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider` → 124 passed in 8.57s.
- `python -m pip --disable-pip-version-check --no-cache-dir wheel --no-build-isolation --no-deps --no-index --wheel-dir "$build_dir" "$build_dir/src"` against a temporary copy of the final source → built `pdf_signer-0.1.0-py3-none-any.whl`. `unzip -l` confirmed the DejaVu font and licence. `python -m pip check` → no broken requirements.
- `git diff --check` → passed.

## Not run and open

- No configured formatter or linter command. No live KDE/Wayland or CV run in this step. The user owns that check.
- Thumbnail root cause from the earlier pixel bisect: IconMode cached a uniform row size based on its label before the asynchronous icon arrived. Changing the grid and pixmap DPR left the cached row tiny. The existing ListMode delegate paints the pixmap in a cell sized for the thumbnail.
- Review the Whiteout wording in both locales against the approved scope. The three rare-PDF cases in round 2 step 16 are accepted limits under the human decision in step 17.

## Design conflicts settled

None. The step 17 decision supersedes the earlier full-removal guarantee.

## Noticed, not touched

None.
