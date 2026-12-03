# Architect, task-020 round 1: design

Design: `docs/design/task-020.md` (about 190 lines). I read the viewer, tools, overlay, forms, links, icons,
strings and docs code; I changed only that file.

Main decisions:
- Text: `core/pagetext.py` reads one page with MuPDF `rawdict` (chars with boxes, canonical space like search and
  links), caret hit-testing along the line direction, cached for 8 pages, limits 100,000 chars / 20,000 lines /
  10 pages per selection. Selection starts only when no tool, overlay, or form field takes the click; links still
  follow on a plain click.
- Area: a tool in the existing tool group; the image is the page clip rendered at 300 dpi (cap 25 MP and 12,000 px per
  edge) with the overlay graphics painted on it (`OverlayGraphic.draw`), PNG on the clipboard (`image/png` + image data).
- Whiteout: characters whose box overlaps a whiteout rectangle are not highlighted or copied (export rule).

Choices I made that you may want to confirm (all small):
1. Reading order is the MuPDF stream order, not re-sorted; one `\n` between lines, blocks and pages.
2. The area image is NOT inverted in dark-pages mode; the tool disarms after one copy; shortcut `Ctrl+Shift+C`.
3. No X11 primary selection; no triple-click/select-all; no autoscroll while dragging.
4. Size limits force small refactors: `page_view.py` (299 lines) gets a `page_zoom.py` split, `main_window.py`
   (300) is not touched, `strings/en.py`/`ru.py` (294) import new keys from `copy_en.py`/`copy_ru.py`.

No new dependency, no workflow change. The orchestrator can approve this design as it is.
After the developer: I review the code, then hand the result to you for acceptance once CI and Package are green.
