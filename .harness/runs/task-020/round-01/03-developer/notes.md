# Task 020 developer notes

## Read

- Approved task design and human handoff. Checked viewing, tools, UI and privacy in `docs/design.md`, the task 019 whiteout rule, architecture, acceptance and python-guidelines.
- Traced the existing page, link, overlay, form, shortcut, rendering, screenshot and packaging paths before editing.

## Changed

- Added canonical MuPDF text extraction, plain-text Copy, drag and word selection, palette highlights, an eight-page cache and a ten-page selection limit. Overlay operations, form editing and clicking links retain priority.
- Added Select area to the toolbar and Edit menu with Ctrl+Shift+C. It composites the live overlays onto a PNG in paper colours at about 300 dpi, capped at 25 MP and 12,000 pixels per edge. Added English and Russian strings, two original icons, acceptance checks and screenshot capture for both themes.
- Added core and real Qt gesture tests for selection, clipboard formats, whiteout, rotated pages, zoom, scans, form and overlay priority, and area failures. The new suppressions are Qt's named overrides (PY-NAME-6) and the positional QAction signal (PY-DEF-3).

## Design conflicts settled

- `docs/design/task-020.md:19` excludes form-widget text. The default call at line 97 includes widget appearances. For pages with widgets, `core/pagetext.py` runs MuPDF's page content and annotation passes with the same text flags and canonical mapping. The regression test confirms overlapping page text and ordinary annotations remain selectable on a rotated form.
- `docs/design/task-020.md:29` requires whiteout masking and line 98 expands ligatures. MuPDF gives trailing letters zero-width boxes at the glyph edge. Those letters share the underlying glyph bounds so a partial whiteout covers the whole ligature. The regression test failed by copying the trailing letter before the fix.
- `docs/design/task-020.md:106` computes the continuous scale while line 144 caps the actual render. Integer rounding and pixel-grid snapping can increase the dimensions. The copy path checks native pixel bounds before rendering and reduces the scale when needed. Coordinates beyond the native raster range or an empty native raster give the existing area failure message and preserve the clipboard.
- PySide 6.12 rejected the typed byte-format argument to `QImage.save` with a QBuffer. Encoding through Qt's QImageWriter fixed the end-to-end PNG tests.

## Verified

- `CI=true QT_QPA_PLATFORM=offscreen python -m pytest -q -ra -o faulthandler_timeout=180` passed on Linux with **1,054 passed, 21 skipped** in 222.38 seconds, including the source installer. Skips covered native non-Linux checks and unavailable network namespaces.
- The regular offscreen run passed with **1,053 passed, 22 skipped**. The additional skip was the CI-only source installer. The focused feature, screenshot, size and quality run passed **52 tests**.
- Ruff check, Ruff format check, strict mypy and `git diff --check` passed. The quality gate includes Linux, Windows and macOS mypy views plus the node ID limit.
- Built the wheel with `pip wheel --no-deps --no-build-isolation` and checked the archive and new resources. Built a Linux PyInstaller bundle with the existing pinned build tools and shared freezer arguments. Verified bundled resources, opened a sample in the frozen app and ran the frozen DOCX/XLSX export smoke.
- Ran `PYTHONPATH=. python tests/ci_screenshots.py --out /tmp/tmp.yXGl4gDEup --expect-platform offscreen`. All 18 PNGs passed validation, including `text-selection-{light,dark}.png` and `area-tool-{light,dark}.png`.

## Open for review

- Architect review, CI screenshots and CI/Package on Linux, Windows and macOS arm64 are pending. The local frozen smoke used Linux offscreen. Focus review on whiteout coverage around ligatures, native clipboard behavior and overlay alignment at the edges of a rotated crop.
- The approved residual risks remain. One native MuPDF operation can stall the viewer, and a user action just before copying can change the active whiteouts.

## Noticed, not touched

- A redundant installer run emitted pytest's 180-second diagnostic while waiting in the pip-backed installer. The final CI-enabled suite passed the installer without application changes.
