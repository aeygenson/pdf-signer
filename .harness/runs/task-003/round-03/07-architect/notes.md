# Architect final review, task-003 round 3

Verdict: rejected (one small gap, then it goes to you for the live check).

What I checked: the security handoff against the code, and the import guards for grp/pwd.
- Product code is fine: `pdf_signer/core/fsutil.py:14-15` imports `grp` and `pwd` inside a guard.
  `tests/test_library_private_group.py:20` does the same.
- Gap: `tests/test_tester_private_group.py:2-3` imports `grp` and `pwd` at module top. The
  `skipif` at line 9 comes too late, so pytest collection fails on Windows. The project is
  cross-platform (architecture 11), so the whole suite would not collect there. The fix is
  one line: import both inside the POSIX-only helper, or use `pytest.importorskip`.

Not sent back: the `settings.py:57` FIFO / symlink read. It comes from task 1 code and is a
local-restore edge case with medium impact. It is outside task-003. I recommend it as a
follow-up task.

I did not run the test suite myself. I rely on the security and tester logs (241 tests pass on
Linux).

After the fix, the final review is only a formality. The task needs the user's live check
(design: acceptance). Please check:
1. Create "Я" signature and initials by typing (Latin and Cyrillic names, a few fonts).
2. Cut a signature from a real scan or photo (rectangle, straighten, threshold slider).
3. Place them on your CV and on a PDF form (also a rotated page); move, resize, undo.
4. Save and open in Okular and Firefox: no white box, sharp print.
5. Check the hotkeys 1-4, and that the library survives a restart.
