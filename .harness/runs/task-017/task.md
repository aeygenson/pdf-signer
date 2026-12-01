PDF Signer, task 17 (plan item 12): rewrite the legacy exceptions to the Python rules.

Why: in task 4 the user decided to keep all behaviour and allow narrow legacy exceptions, then "rewrite properly in a later, lower-priority task" (user's words, 2026-11-28). Items 1-11 are merged (tasks 1-16). This is that task.

Source of truth: docs/python-guidelines.md (the rules and the table "Legacy exceptions and follow-ups"), docs/design.md section 10 item 12, section 9 (quality and checks), the task 4 decision in .harness/runs/task-004/round-01/08-human/handoff.json.

## Scope
1. PY-DEF-2: split `core/bake.py` `bake`, `core/whiteout.py` `verify_stream_text` and `settings.py` `Settings.load` into small functions, and remove their C901/PLR0915 suppressions. These are security-sensitive (whiteout, baking, saving, settings with backups): the behaviour must stay exactly the same. Before splitting, add characterization tests that pin the current behaviour where existing tests do not; existing tests stay unchanged. Security reviews the split.
2. PY-ERR-7: `core/fsutil.py` `atomic_write_bytes`: a directory-close error after the replacement is already committed must not be reported as a failed save. Treat it like the existing post-commit sync warning (log it, the save succeeded). In the UI, any error that happens after the file is already saved is shown as a warning that says the file was saved (design.md item 12: «ошибка после сохранения — показывать как предупреждение «файл сохранён»»), never as "save failed". Strings ru and en.
3. PY-DEF-3 positional boolean flags: in the app's own functions (for example `ask_password(parent, wrong)`, `set_dark`, `toggle_dark_pages`), make flags keyword-only where they are not delivered positionally by Qt. Where Qt calls with a positional argument (slots, overrides, Qt API calls), keep the narrow suppression with its reason.
4. Review the other legacy rows: `Settings.load` TRY004/TRY301; the test `test_library_behind_group_writable_ancestors` PLR0915; PY-DEF-4 `LibraryStorage.__init__` (check whether it still applies after task 16's SQLite library; keep the contract for existing callers unless the architect shows a safe change). Fix what can be fixed without a behaviour change; anything kept stays in the table with a reason.
5. Update the "Legacy exceptions and follow-ups" table and the rule cells in docs/python-guidelines.md so the document is true at the end. The final report lists every suppression that remains, with its rule ID and reason.

## Orchestrator constraints
- The architect writes a short task design (docs/design/task-017.md, <= 200 lines): for each function, the planned split, which tests pin it, and the risk. The orchestrator approves it, or asks the user only if it needs a product decision or a dependency.
- ONE developer round for all the work; remaining rounds are for fixes from review and from real CI, which the orchestrator runs by pushing the task branch (CI and Package workflows on linux, windows, macos-arm).
- No new suppressions without a reason in the report.

## Rules
- No user-visible behaviour change except item 2 (post-save errors shown as a "saved" warning). Files <= 300 lines, strings ru and en, gate clean. No new dependencies.
- The installed (PyInstaller) app keeps working: the smoke tests of the built app stay green.
- Test node IDs stay <= 200 characters (tests/test_collection_ids.py).
- User rule: whiteout is a visual cover, not redaction. Rare races caused by the user's own action in a split second are documented as residual risks.

## Acceptance
- The C901/PLR0915 suppressions on bake, verify_stream_text and Settings.load are gone; ruff and mypy clean; the table matches the code.
- Characterization tests for the three split functions; tests for the post-commit warning path (fsutil and the UI message).
- Full suite and gate green locally on Linux; CI and Package green on linux, windows and macos-arm.
