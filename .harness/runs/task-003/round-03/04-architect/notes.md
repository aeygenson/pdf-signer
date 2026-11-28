# Architect review, task-003 round 3

**Read:** the user's regression notes (round-03/02-human), `core/fsutil.py`, the open_error use in `store.py`, `signature_menu.py` and `library_dialog.py`, `tests/test_library_private_group.py`, and the rule in `docs/architecture.md:211`.

**Checked against the user's three requirements:**
1. Ancestor rule: a group-writable ancestor is accepted only when its gid is the user's primary gid, the group name equals the user name, the group has no other members, and no other account has it as primary group. Other-writable directories, foreign owners and symlinks are still rejected. The same `ensure_safe_parent` is used by settings. The rule is documented in `docs/architecture.md`.
2. Fail loudly: `Library.open_error` is shown in the Signature menu, the Manage dialog and the status bar, in ru and en. The tests check the text in both languages and that the files stay unchanged.
3. Tests: the parametrized cases are private group (loads, modes stay 775), shared group, extra member and extra primary account (the last three are rejected with the visible message). The skipif is only for non-POSIX systems, which is legitimate.

**Not run:** I have no shell in this role, so I did not run the test suite myself. I rely on the developer's report of 233 passing; the tester should re-run it.

**Small remark:** the settings leaf read at `settings.py:57` is still the separate follow-up the developer recorded. It is not part of this regression.

**For the user's live check:** the library should show your existing signatures again on your machine. Then do the CV and form signing, save, and open the result in Okular and Firefox.

Verdict: approved, next the tester.
