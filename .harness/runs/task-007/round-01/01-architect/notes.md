# task-007 architect notes (design)

Design: `docs/design/task-007.md`. Also changed: the forms row in `docs/architecture.md`.

Main decisions:
1. Form edits are written into the live in-memory document by our own xref-level code. The code never uses MuPDF field APIs, so PDF JavaScript is never run. Render, undo and save then use the existing paths. Fonts: a standard-14 field font is kept only if it can show the text. Otherwise DejaVu is embedded and set in `/DA` and `/DR`.
2. "Make flat" is a save variant (File → "Save flattened copy as…", default `<name>_flat.pdf`). Flatten and orphan-field pruning (page delete) run inside `bake` right after `select`, so overlays end up above the flattened fields.
3. XFA turns form support off for the whole document, with a status-bar notice. /Sig fields are shown but never edited. Any save of a document with a signed /Sig field asks first.

Choices I made that you can overrule:
- Flatten also bakes /Sig appearances and drops the signature, after a stronger warning.
- Tab visits only editable fields, and a radio group counts as one stop.
- If MuPDF turns out to run JS on open, the developer stops with `needs_human`.
- `Document.bake` in PyMuPDF 2.2 is unverified (I could not run code). The design names a fallback and a post-check.

I did not run anything. This was a read-only review plus design; the 5 steps are for the developer.
