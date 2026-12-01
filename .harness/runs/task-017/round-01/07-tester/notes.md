# Tester notes, task-017 round 1

## Read
Design, developer notes, diff of fsutil.py, save_actions.py, test_library_private_group.py, new tests.

## Added
tests/test_save_failed_replace_ui.py (en/ru): os.replace fails -> target keeps old bytes, dialog is error.title + save.failed (not the "saved" warning), no .tmp left, document and open edits stay, still dirty.
The check that the reload warning keeps the open edits already exists in test_save_after_commit_ui.py (reload/switch stages assert same document and the overlay item); I read it and it is a real check.

## Ran
- ruff check, ruff format --check, mypy pdf_signer tests: clean.
- Full suite (offscreen): 924 passed, 19 skipped (the 2 new tests included).
- Mutation in a temp copy (deleted afterwards): close error after commit re-raised, and reload failure shown through _open_error: 5 tests failed as expected.

## Weakened-check flags
test_library_private_group.py: skip and noqa are the POSIX guard and grp/pwd imports moved into _fake_accounts, with reason. Fine. One side effect: on Windows the library setup now runs before the skip; harmless.

## Not run
Frozen (PyInstaller) smoke and CI/Package on windows/macos: not available locally. Whiteout/bake audit order not mutation-tested; left to security review.
