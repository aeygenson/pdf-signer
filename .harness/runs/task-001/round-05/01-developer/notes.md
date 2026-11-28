# Task 001 · Developer · Round 5

## Read and changed

- Read the full approved product design, task contract, architecture sections for the viewer and settings, earlier handoffs and human decisions, and the relevant viewer code, tests, and packaging scripts.
- The old dock had no collapsible divider and no persisted visibility or width. A horizontal splitter now supports dragging and edge collapse. The View menu, F4, and toolbar share a checkable action. `test_panel_visibility_preserves_top_page` covers F4, toolbar restore, viewport growth, fit-width zoom, and top-page stability. `test_divider_collapse_and_resize_modes` covers mouse collapse, fit-page height, custom zoom and vertical position, and restoring the panel width after reopening. `test_thumbnail_settings` covers the settings round trip.
- Thumbnail size previously came solely from dock width. The default longest edge is now 200 logical pixels, and the panel and images resize together from 100 to 400 pixels. `test_thumbnail_size_controls` covers both translated View actions, Ctrl+wheel, persistence, DPR-aware re-render, the page number, and the current thumbnail selection. `test_thumbnail_settings` covers defaults, invalid values and clamping. `test_thumbnail_size_follows_divider` now drives the actual mouse handle and retains the raster sizing and navigation assertions.
- Resizing the viewport now preserves its top document position within scroll bounds. Fit modes recalculate their scale and retain the existing debounced, lazy page rendering. The long-strip test counts page-strip raster calls using the clip argument because the larger thumbnails can reach the same raster scale at 2×.
- Updated the architecture to describe the panel, viewport behavior, and defaulted settings fields. Kept the PDF link implementation intact. The existing file-size test passes. No tests were skipped.

## Commands and results

- Before the fix, `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q tests/test_thumbnail_panel.py` printed `3 failed in 0.25s`. The regressions reproduced the missing top-position and settings interfaces and a 184-pixel thumbnail edge in place of 200.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` printed `36 passed in 1.43s`.
- `QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=2 .venv/bin/python -m pytest -q tests/test_thumbnail_panel.py tests/test_viewer.py` printed `10 passed in 1.17s`.
- `bash /tmp/pdf-signer-check-isolation-001.sh` exited 0 using the local wheelhouse, built and installed the package, validated the desktop entry, and printed `MimeType=application/pdf;`. Its installed-entry-point smoke used a Qt timer to submit a search. Output was `long.pdf: 120 pages, 120 search highlights, widget grab succeeded.` and `rotated.pdf: 1 pages, 1 search highlights, widget grab succeeded.` Both library fixture checks printed `OK`. The script ended with `All three shadow modules ignored; temporary HOME empty after uninstall.`
- In a separate temporary HOME, ran `./install.sh` twice with `PIP_NO_INDEX=1` and the local wheelhouse. Both logs printed `Successfully built pdf-signer`. `desktop-file-validate` exited 0. Running the installed launcher offscreen on `long.pdf` until the 2-second timeout exited 124 and recorded the file in recents. `./uninstall.sh </dev/null` then left only `.config/pdf-signer/settings.json`.
- `bash -n` on both scripts, `/tmp/pdf-signer-shellcheck.NUYEQd/shellcheck install.sh uninstall.sh`, and `git diff --check` exited 0. The project specifies no required Python formatter or linter.

## Open checks

The live KDE/Wayland and physical HiDPI checks remain with the user. Review focus is divider collapse and restore, fit modes at varying viewport sizes, and thumbnail selection and captions.

## Design conflicts settled

None.

## Noticed, not touched

None.
