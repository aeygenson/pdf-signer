# task-019 design: docs/design/task-019.md (about 245 lines)

Main decisions:
1. Export reads a snapshot of the open document (`export_bytes()`, page order, whiteout rects), no baking. A worker thread opens its own PyMuPDF copy. Text, images and table cells at least 50% covered by a whiteout are left out. The dialog always shows "whiteout is not redaction" and "layout is approximate".
2. New package `pdf_signer/core/export/`: neutral model, PyMuPDF extraction (text blocks, `find_tables`, images), writers for docx (python-docx), xlsx (openpyxl) and odt/ods (our own `zipfile` writer). Limits as agreed in round 1; images and tables past their limits are skipped and reported, pages/size/time/text are hard errors.
3. Safety: all xlsx/ods cells are written as strings (no formula injection), control characters are cleaned, output goes through `atomic_write_bytes` with a package verify step, target always has the format suffix (never `.pdf`).

Points for you to check (my decisions, not asked before):
- Signatures, typed text and marks added in the app are NOT exported (only whiteouts count). The dialog says so.
- All cells in xlsx/ods are text (no number detection).
- Built-app proof: no way to run an export in the frozen app without a new flag, so the proof is the bundle check (`docx` template, imports); a new flag is "ask first".
- One slow MuPDF call on one page cannot be interrupted (60 s limit is checked between steps). A child process was rejected as too big.
- Not run: nothing (design only, no code). Facts on PyPI pins come from the orchestrator's check.
