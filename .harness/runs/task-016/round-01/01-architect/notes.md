# Architect, task-016, design

Design: `docs/design/task-016.md` (about 250 lines). I read the library code (`library/store.py`, `storage.py`, `model.py`), `paths.py`, `fsutil.py`, the library dialog, the signature menu, `uninstall.sh`, the CI screenshot script and design.md section 5. I did not run any tests (design only).

Main decisions:
1. `library.sqlite3` (tables meta, person, item with the PNG as a BLOB; no WAL, one short connection per operation, `BEGIN IMMEDIATE`, a revision counter to stop lost updates between two windows). `Library` public methods stay the same.
2. Migration builds a temp DB, compares every image byte by byte against the files read again, publishes it atomically (`os.link`), then only moves the old files into `legacy-library/` (nothing is deleted). It is idempotent at every crash point. If it fails: the old library is shown read-only with a message and retried next start.
3. Export is one JSON file (base64 PNGs, version marker, no ids or paths, 0600, atomic, warning shown first). Import validates everything first, never uses anything from the file as a path, and merges in one transaction: new ids, same-name person merged, exact duplicates skipped, hotkeys only if free.

Refinements of the orchestrator defaults (please check):
- Degraded mode after a failed migration is read-only (you can still sign, you cannot edit). Editing would need the old JSON writer kept in the code.
- Same person name on import = same person; same label stays a separate entry.
- Missing `library.json` with leftover PNGs adopts the PNGs (they are user data).
- `uninstall.sh` also has to learn the new files (otherwise the library is never offered for deletion). `ci_screenshots.py` adds `library-light/dark.png`; the workflow is not changed (the `shots/` folder is uploaded whole).
- Typed-signature settings: nothing like that is stored in the library today (only the rendered PNG and `source`), so nothing extra is exported.

No product decision or new dependency is needed, so I do not need the user; the orchestrator can approve.
