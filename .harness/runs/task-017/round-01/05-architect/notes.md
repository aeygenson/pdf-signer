# Task 017 · architect review · round 1

## Read
Design `docs/design/task-017.md`, developer notes, `fsutil.py`, `save_actions.py`, and a grep of all `noqa`/`type: ignore` in the code. I did not run the tests; I rely on the developer's log (922 passed, gate clean) and the harness facts.

## Result: matches the design
- C901/PLR0915 on `bake`, `verify_stream_text`, `Settings.load` are gone; TRY004/TRY301 on settings are gone. Audit helpers moved to `core/bake_audit.py` and `core/whiteout_coverage.py` (design allowed the file split for the 300-line limit).
- `atomic_write_bytes`: `committed` flag; close and staging-unlink errors after the replace are logged, and a close error after a failed replace does not hide the replace error (`fsutil.py:166-222`).
- `save_actions.py`: `_after_save` shows `save.saved_title` plus `save.reload_failed` or `save.after_error`, never `save.failed`, after commit.
- The remaining FBT/PLR0915/TRY301 suppressions are exactly the Qt-positional ones and the three long UI scenarios from the design, each with a reason. No new suppressions.
- The "skip" and "silenced" flags on `tests/test_library_private_group.py` are the POSIX guard and the `grp`/`pwd` imports (PLC0415, with reason), moved into the split helper. The original guard is kept.

## Small differences (not a reason to reject)
- `thumbnail_probe.py:99` also keeps an FBT003 for the Qt wheel call (a third site, same reason).
- `_after_save` also covers errors in `set_document`, and the settings save is asked to propagate (`raise_on_error=True`); this goes slightly beyond the design but fits item 12.

## For the user
Frozen-app/Package and CI on linux, windows and macos-arm run by the orchestrator when the branch is pushed. Security should trace the whiteout audit order, as the design says.
