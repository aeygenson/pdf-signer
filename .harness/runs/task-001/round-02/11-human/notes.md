User live check on KDE/Wayland: page thumbnails are too small. Make them bigger and adjustable.
- Default thumbnail size 200 px (longest edge, logical px), range 100-400 px.
- Change size with Ctrl+mouse wheel over the thumbnails panel and with View menu items 'Larger thumbnails' / 'Smaller thumbnails' (tr keys in ru and en).
- Remember the size in settings.json as a new field with a default (architecture section 5: new fields get defaults, no version bump); invalid values fall back to the default, out-of-range values are clamped.
- The dock width follows the thumbnail size so a thumbnail is never cut off; page number shown under each thumbnail; the current page stays highlighted.
- Thumbnails stay sharp on HiDPI (render at size * devicePixelRatio) and re-render lazily after a size change, keeping the one-per-tick queue.
- Tests: settings default/clamp/invalid, size change re-renders, no .py file over 300 lines.
Not a problem: the user's 4-page file (~/ae_cv.pdf) really has 4 pages; the page count is correct.