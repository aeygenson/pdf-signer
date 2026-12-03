PDF Signer, task 20 (new plan item 15): select and copy text and image areas from the PDF.

Why: all 14 plan items are merged (tasks 1-19). While using the installed app on Linux the user found a gap: they can open a PDF but cannot select text with the mouse or select part of a page as a picture and copy it to the clipboard.

Source of truth: docs/design.md (sections 3.1 viewing, 3.3 tools, 4 UI, 5 privacy), docs/architecture.md, docs/python-guidelines.md, docs/acceptance.md, docs/design/task-019.md (the "as on screen" whiteout rule for export).

## Product (user decisions, 2026-12-03)
1. Text selection is the default mouse mode: when no tool is armed, dragging over page text selects it (like Okular or Acrobat), highlighted on the page, across lines and, if simple, across pages; double-click selects a word. Ctrl+C (Cmd+C on macOS) and a context menu item "Copy" copy the selected text as plain text, in reading order, with line breaks. Clicking elsewhere or Esc clears the selection. Dragging an existing overlay (signature, text, etc.) keeps working as now and wins over text selection.
2. A new tool "Select area" (toolbar button with our own SVG icon, menu item, shortcut chosen by the architect without clashing): drag a rectangle on a page; the area is copied as an image. Edit menu also gets "Copy" and "Select area".
3. The area image is "as on screen, sharp": the page area with the added but not yet saved overlays (signatures, initials, text, dates, marks, whiteout) drawn as they appear, rendered at about 300 dpi whatever the current zoom, with bounded pixel size (cap the pixels for huge areas; say how).
4. Text under a whiteout is NOT copied (same rule as export: what is covered on screen is not copied). Whiteout stays a visual cover in the saved PDF; this is only about copying.
5. Scans with no text layer: text selection finds nothing; the area tool works. A short hint (status bar or tooltip) may say that the page has no text to select; no OCR.
6. Strings ru and en; light and dark themes; works for rotated pages and any zoom.

## Orchestrator constraints
- No new dependencies (PyMuPDF and Qt already give text extraction with positions and the clipboard). If one seems needed, stop with needs_human.
- The architect writes a short task design (docs/design/task-020.md, <= 200 lines): how text hit-testing works (PyMuPDF words/chars with rects, mapping through page rotation and zoom), selection model, interaction with overlays and the existing tools and form fields (clicking a form field still edits it), clipboard formats (text/plain; image/png), rendering of the area with overlays, limits for hostile PDFs (huge pages, millions of characters: bounded time and memory, no GUI freeze beyond a short moment, extraction cached per page and dropped with the page). The orchestrator approves it, or asks the user if it needs a product decision.
- ONE developer round for the work; remaining rounds are for review and real CI fixes, which the orchestrator runs by pushing the task branch (CI and Package on linux, windows, macos-arm).
- At the end the architect hands the result to the human for acceptance (do not finish the task directly): the orchestrator accepts only after CI and Package are green on all three systems.

## Rules
- Files <= 300 lines, gate clean, test node IDs <= 200 characters. No other behaviour change.
- Nothing from the PDF is used as a path or a command; clipboard content is data only.
- User rule: whiteout is a visual cover, not redaction; rare races from the user's own action in a split second are documented as residual risks.
- The installed (PyInstaller) app keeps working: the built-app smoke tests stay green.

## Acceptance
- Tests: drag-select across lines copies the exact text (Latin and Cyrillic) in reading order; double-click word; selection on a rotated page and at two zoom levels; overlay drag still moves the overlay; form field still edits; text under a whiteout is not copied; area copy puts a PNG on the clipboard whose size matches ~300 dpi and which contains an unsaved overlay's pixels; huge area is capped; scan page gives no text and the area tool still works; Esc and click clear; ru/en strings; Ctrl+C with nothing selected does nothing.
- docs/acceptance.md gains rows for text copy and area copy; screenshots of a text selection and of the area tool (light and dark) from CI.
- Full suite and gate green locally on Linux; CI and Package green on linux, windows and macos-arm.
