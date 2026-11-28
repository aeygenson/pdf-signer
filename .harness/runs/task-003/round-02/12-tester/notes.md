# Tester, round 2 (after the security fixes)
Read: fsutil.py (ensure_safe_parent, private entry checks), scan_source.py size checks, the developer's new tests.
Ran: full suite, offscreen Qt, main venv: 221 passed, 0 skipped (-rs).
Added tests/test_tester_round2_security.py (6 tests, pass): symlinked ancestor rejected, other-writable ancestor rejected with nothing created, normal path gives a 0700 dir, FIFO and directory scan inputs refused, file just over the limit refused.
Not done: mutation checks in a temp copy (skipped for time). Windows/macOS and the live check (real scan, CV, form, Okular/Firefox) not run.
Note: a home directory that is group-writable (0775) now makes the library read-only. That follows the user's decision; it is mentioned only so it is not a surprise.
Open: nothing found.
