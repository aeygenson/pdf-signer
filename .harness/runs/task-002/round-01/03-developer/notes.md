# Task 002, round 1, developer

## Read

- User approval and amendments in `round-01/02-human`, architect handoff, `docs/design/task-002.md`, product design §§3.2–3.6, 5, 8, 8а, 9, and architecture §§2, 3, 8, 11.
- Thumbnail model and viewer wiring, renderer entry point, PDF fixture, existing thumbnail tests, and package/test configuration.

## Cause and changes

- The initial probe failed at all three DPRs. At width 260, the measured non-background height was 16, 24, and 32 device pixels against expected heights of 220, 330, and 440.
- A throwaway offscreen Qt probe at DPR 1.5 used the production model, a solid magenta raster, and a 404 px viewport. With a 404 × 412 grid, default IconMode held the row at 20 × 17 logical px even when the delegate size hint reported 276 × 382. Removing the grid kept the same tiny rectangle. Both pixmap DPR tags (1 and 1.5) yielded the same 664 magenta pixels in IconMode. ListMode alone widened the row to 404 px but still laid it out at 17 px high. Direct pixmap painting produced the large raster in both modes when allowed to paint past the undersized rectangle, proving that the pixmap could be painted. In a second IconMode probe, after DecorationRole changed and `doItemsLayout()` ran, the uniform-size rectangle stayed 20 × 17, while turning uniform sizing off let it grow from 13 × 17 to 325 × 414. The old layout was sized from the label and kept that cached uniform size when the asynchronous icon arrived.
- `ui/thumbnails.py` now uses ListMode, visible-index cache scheduling, and direct DPR-tagged pixmaps. `ui/thumbnail_delegate.py` reserves the full row before the raster arrives and paints the aspect-fit page, number, and current-page frame. The current page is independent of the list selection.
- Added subprocess panel grabs at DPR 1, 1.5, 2 and direct delegate paint checks at DPR 1 and 2. Updated existing thumbnail assertions for pixmaps, row sizing, and the current-page role, and checked extended selection.
- Updated the task design as requested for multiline text, content-removing whiteout, and the later native font subsetting check.

## Commands and results

- Before the fix, `/home/alex/code/pdf-signer/.venv/bin/python -m pytest -q tests/test_thumbnail_pixels.py` returned **3 failed in 5.56s**. The same command after the fix returned **3 passed in 4.59s**, before additional delegate and selection checks were added.
- Final `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q` returned **43 passed in 6.21s**.
- Setuptools wheel build via `/home/alex/code/pdf-signer/.venv/bin/python -c 'from setuptools.build_meta import build_wheel; print(build_wheel("dist"))'` on a temporary copy returned **pdf_signer-0.1.0-py3-none-any.whl**.
- `git diff --check` passed. The project names no formatter or linter command and calls Ruff-style formatting optional.

## Open

1. Please check the CV on KDE/Wayland at narrow and wide panel widths, then hide/show with F4 and resize with Ctrl+wheel. Check that the portrait thumbnail grows with the panel, stays centred with its page number below, and that the current-page frame follows navigation. Recommend continuing to Step 2 once this passes.
2. Steps 2–8 and the native font subsetting check remain pending at the user-approved Step 1 checkpoint.

## Design conflicts settled

None in Step 1.

## Noticed, not touched

None.
