Round 2 review (architect): approved.

Read: the design, windows_export.py, db.py (_revision), test_code_quality.py. I did not run tests (no shell in this role).

- Windows export stage: it is created with CreateFileW using CREATE_NEW and a protected DACL for the current user. A FAT volume without ACLs is the only exception. No chmod is needed afterwards.
- NULL or missing revision: `_revision` raises DbProblem("corrupt") for a missing, NULL, non-decimal or < 1 value.
- Test node IDs: tests/test_code_quality.py:25 now fails if a collected test ID is longer than 200 characters.

The `noqa` comments I saw carry a PY-* reason.
