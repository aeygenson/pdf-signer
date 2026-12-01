# task-016 architect review (round 1): approved

**Read:** design, storage.py, migrate.py, file list, test names, uninstall.sh, screenshot hooks, line counts (all files <= 300; db.py is 297).

**Matches the design:** the new modules (db, schema, legacy, migrate, transfer, transfer_io, ui/library_transfer); the open sequence with a degraded read-only mode; migration through a staging file, compare, hard-link publish and a backup move with a collision suffix; `library.sqlite3` and `legacy-library` covered in uninstall.sh; `library-light/dark` screenshots and their test.

**Silenced checks:** each `noqa` / `type: ignore` carries a PY-* reason and is acceptable. The skips are platform guards (POSIX modes, hard links).

**Small differences, not blocking:**
- No separate `test_library_corrupt_db.py`. The corrupt, version and locked cases live in `test_library_db.py` and `test_library_transfer_ui.py`.
- Hostile-import tests are consolidated into fewer parametrized tests.

**Not run:** I have no shell in this step, so I did not run the suite or the gate. The tester must run the full suite, ruff and mypy, and check that the hostile-file and crash-at-each-step cases are really covered.

**For the user later:** a live check of the installed app on Windows and macOS (migrating an old library, export and import between machines), and the CI screenshots.
