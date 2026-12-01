# Tester, task-016, round 1: approved

**Ran** (main venv, offscreen): full suite `pytest -q -ra` = 780 passed, 17 skipped (all skips are native Windows/macOS, opt-in desktop, no network namespace). Skipped/silenced checks flagged by the harness: platform guards and PY-* reasoned suppressions, acceptable.

**Added** (tests only):
- `tests/test_library_adversarial.py` (migration): corrupt / wrong-version / >2 MB index adopts orphan images, old index kept byte-equal in the backup; missing / garbage / truncated / size-mismatched PNG skipped with `migrated_partial` and kept in backup; empty legacy library; stray `library.json` after migration is moved to `.1`, not imported; symlinked legacy image leaves all old files untouched; **real hard kill (`os._exit`) in a subprocess** after flush, compare, publish and after each of the 3 backup moves, then rerun gives the same final tree and data as an uninterrupted run.
- `tests/test_library_hostile_import.py`: wrong-typed fields, bad base64/truncated/fake PNG, NaN/float/BOM/non-object headers, bad people, 300M decompression-bomb PNG, FIFO import (no hang), only the chosen file is opened, import/export on a corrupt DB refused with file bytes unchanged, unicode round trip.
- 45 new tests pass; ruff check, ruff format, mypy clean; files <= 300 lines; `test_code_quality.py` green.

**Can they fail?** In a temp copy I removed the byte compare in `_compare` (test fails), removed the image-size check in migration (fails). Dropping the unknown-`ref` check or base64 `validate=True` is not caught by my new files; the existing `test_library_transfer.py` cases cover them.

**Observation, not an issue:** a PNG with trailing bytes after IEND is accepted (same `image_size` rule as before this task).

**Not run:** real Windows/macOS, installed app, CI/Package, hard-link-less filesystems, two-window UI races beyond existing tests.
