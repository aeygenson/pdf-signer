# task-001 · round 3 · developer

## Read

Read the approved product design and task contract, the earlier handoffs including the KDE/Wayland decision, and the thumbnail, viewer, rendering, packaging, and test code. The thumbnail finding is new in round 3.

## Changed

- `pdf_signer/ui/thumbnails.py` and `pdf_signer/ui/main_window.py`. The old dock used a fixed 120-logical-pixel icon and raster size. The dock starts at 224 logical pixels wide. Dragging the divider between the thumbnails and the PDF resizes both the panel and the previews. The previews rerender lazily at the new size and device pixel ratio. The setting is session-local and uses the existing dock layout without changing the settings schema.
- `tests/test_viewer.py`. Added a regression test for a larger default, resizing in both directions, fresh rasters at the current device pixel ratio, a single-column grid, and click navigation.
- `docs/architecture.md`. Updated the thumbnail rendering and sizing description.

## Ran

- Before the fix, `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q tests/test_viewer.py::test_thumbnail_size_follows_dock_width` returned `1 failed in 0.19s` with `assert 120 >= 180`. The same command after the fix returned `1 passed in 0.18s`.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` returned `30 passed in 1.09s`. The long-strip test opens a generated 120-page PDF with rotated pages, navigates to page 111, searches for “Signing”, finds three hits, and verifies the highlight on the rotated page.
- `QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=2 .venv/bin/python -m pytest -q tests/test_viewer.py::test_thumbnail_size_follows_dock_width` returned `1 passed in 0.19s`.
- `.venv/bin/python -m pip wheel --no-cache-dir --no-deps --no-build-isolation --wheel-dir <temp>/build .` returned `Successfully built pdf-signer`.
- With a temporary HOME and the existing local wheelhouse (`PIP_NO_INDEX=1`), ran `./install.sh` twice. Both exited 0. The launcher and icon were present and the desktop entry contained `MimeType=application/pdf;`. Ran the installed launcher offscreen with separate generated 120-page and 90°-rotated PDF arguments. Each launch added its PDF to recent files and stayed running until the deliberate two-second timeout (exit 124).
- Ran `./uninstall.sh </dev/null` in that HOME after seeding library files. It exited 0. The only remaining files were `.config/pdf-signer/settings.json`, `.local/share/pdf-signer/library.json`, and `.local/share/pdf-signer/signatures/fixture.png`.
- `git diff --check`, `bash -n install.sh uninstall.sh`, and `/tmp/pdf-signer-shellcheck.NUYEQd/shellcheck install.sh uninstall.sh` exited 0 with no output.

## Open

The resize test uses Qt's dock resizing API offscreen. The actual pointer drag and default thumbnail appearance on KDE/Wayland still need a live check. The project defines no required Python formatter command. This round skipped or weakened no tests.

## Noticed, not touched

None.
