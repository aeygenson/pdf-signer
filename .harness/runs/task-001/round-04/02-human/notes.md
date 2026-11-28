User live check, addition (keep everything from your previous step): the thumbnails side panel and the page view.
- The panel width changes with the mouse (drag the divider), as now.
- The panel can be hidden completely and shown again: View menu toggle "Thumbnails" with a shortcut (F4), a toolbar button, and also by dragging the divider all the way to the edge (collapses instead of leaving a sliver). Its visibility and width are remembered in settings.json (new fields with defaults, architecture section 5).
- The pages adapt to the space: whenever the page view's viewport changes size (panel resized, hidden or shown, window resized), the current zoom mode is re-applied — "fit width" makes the pages fill the new width, "fit page" fits the whole page; a custom zoom keeps its zoom and keeps the same page position in view. Re-rendering stays debounced and lazy (architecture section 4), no flicker loops.
- Tests (headless): hiding/showing the panel changes the viewport width and, in fit-width mode, the zoom; the page under the viewport top stays the same; settings round trip for visibility and width.

STILL MISSING from round-03/02-human (second time; do it in this step, and list each item with its test in notes.md):
- Ctrl+mouse wheel over the thumbnails panel and View menu items 'Larger thumbnails' / 'Smaller thumbnails' (tr keys ru/en) change the thumbnail size, range 100-400 px;
- the thumbnail size persists in settings.json (new field with default; invalid -> default, out of range -> clamped) with tests;
- page number under each thumbnail, current page highlighted.