PDF Signer, task 19 (plan item 14): export PDF to Word, Excel and open formats.

Why: items 1-13 are merged (tasks 1-18). Item 14 is the next level.

Source of truth: docs/design.md section 3.10 (the whole paragraph is the product spec), section 4 (UI), section 5 (privacy, files), docs/architecture.md, docs/python-guidelines.md, docs/acceptance.md.

## Product (from design.md 3.10)
- For ordinary text PDFs (not scans): «Файл → Экспорт» with a format choice: Word (.docx), Excel (.xlsx), LibreOffice (.odt / .ods).
- .docx / .odt: text, paragraphs, images, simple tables. .xlsx / .ods: tables found in the PDF go into cells.
- If the PDF has no text layer (a scan), the app says so and suggests recognising it first with an external program (for example OCRmyPDF), then exporting. No built-in OCR (user decision).
- Layout is approximate; this is stated in the UI or the docs.
- Export never changes the source PDF; the output is written atomically with the same file-permission rules as saving.

## Library choice (architect, FIRST step)
The architect proposes the conversion approach before any code: candidate libraries or tools (Python packages, LibreOffice which the app already uses for .docx/.odt import, PyMuPDF's own text/table extraction, or writing the formats with a small library), with for each: licence (the app is AGPL-3.0; the licence must be compatible), maintenance, size in the installed app, Windows/macOS arm64/Linux wheels for Python 3.14, quality on text, paragraphs, images and tables, and what it needs at run time. Recommend one, with a fallback. This is a NEW DEPENDENCY decision: stop with needs_human and the comparison so the orchestrator can ask the user. No code before the user's answer.

## Orchestrator constraints
- After the user's answer: the architect writes a short task design (docs/design/task-019.md, <= 250 lines); the orchestrator approves it.
- Then ONE developer round for the work; remaining rounds are for review and real CI fixes, which the orchestrator runs by pushing the task branch (CI and Package on linux, windows, macos-arm).
- The PyInstaller build must include the new library, and the built-app smoke tests stay green.
- At the end the architect hands the result to the human for acceptance (do not finish the task directly): the orchestrator accepts only after CI and Package are green on all three systems.

## Rules
- Files <= 300 lines, strings ru and en, gate clean. Test node IDs <= 200 characters.
- No other behaviour change. Paths only from the user's file dialog; nothing from the PDF is used as a path.
- Hostile PDFs: bounded time and memory for export (page and size limits like the viewer), clear error, no crash.
- User rule: whiteout is a visual cover, not redaction. Export uses the document as it is on disk or as currently shown? The architect decides and states it; whiteout covers are visual only, so text under a whiteout may appear in the export unless the export works from the baked (saved) result. Flag this to the user as part of the design.

## Acceptance
- Tests: text PDF to each of the four formats read back (text, paragraphs, an image, a simple table into cells), scan PDF gives the "no text layer" message, hostile and huge PDFs, cancel, write failure keeps no partial file, both languages.
- docs/acceptance.md gains a row for export; screenshots of the export dialog (light and dark) from CI.
- Full suite and gate green locally on Linux; CI and Package green on linux, windows and macos-arm.
