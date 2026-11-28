# Tester, task-003 round 3

Read: fsutil.py ancestor rule, store.py open_error, tests/test_library_private_group.py.
Ran: full suite, 233 passed, 0 skipped.
Added tests/test_tester_private_group.py (8 tests, pass): private 775 ok; supplementary (non-primary) gid rejected; group name != user name rejected; o+w (777/757/772) rejected even with private group; symlink ancestor rejected; missing passwd entry rejected.
Not done: mutation runs in a temp copy; live check on the user's real machine (library should show again) and Okular/Firefox check.
Open: settings leaf read at settings.py:57 (known follow-up, out of scope).
