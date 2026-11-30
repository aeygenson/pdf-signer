# Architect review, task-011 round 1

Read: design, ci.yml, app.py, open_events.py, shortcuts.py, convert_archive.py, suppression sites. Not run (no shell for this role): tests/gate; I rely on the developer's reported 522 passing and the tester.

Findings: code matches the design (create_window/first_file_argument, FileOpenFilter queue cap 8, sequences, ZIP bound via zip_bounds, workflow per Change 7). Suppressions each have a reason. No taskkill left in code; docs updated.

Open / for others:
- Action SHA pins cannot be verified offline; CI will show.
- Real Windows/macOS results come only from the orchestrator's CI run; expect extra rounds.
- User check (Linux): open a PDF and a .docx from the command line, and check File>Open/Save/Undo/Redo/Find/zoom shortcuts work as before.
