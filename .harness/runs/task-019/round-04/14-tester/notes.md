# Tester, round 4 (re-check of the Windows DACL-preserving export)

Read: diff of fsutil.py, windows_export.py, export/writer.py, tests/test_export_security.py.
Ran (temp venv with the pinned python-docx/openpyxl/lxml added on top of the shared venv, offscreen Qt):
- export security/probe tests (4 files): 28 passed, 2 skipped (the two skips are Windows-only DACL/rename tests).
- full suite: 1009 passed, 22 skipped; 3 mypy cases (linux/windows/macos) failed.
  Cause: my environment has an unpinned `types-openpyxl` in the shared venv, so the `type: ignore`
  comments for openpyxl read as "unused" (19 errors, all openpyxl-related, none in the new Windows code).
  The project does not pin that stub, so CI should not see this. Not a code defect; CI mypy is the proof.
Not run: the real Windows path (ctypes DACL calls, CreateFileW with the destination descriptor, rename semantics). Linux can't run it; it needs the CI windows job. The Linux-simulated tests cover: stage used for private export, ACL failure leaves destination untouched and no stray files.
Reading notes: the Windows path refuses reparse-point/non-regular existing destinations with a clear write_failed error (a change from replacing a symlink, only for export). Linux behaviour unchanged.
No mutation copy made (low value without Windows).
Open: confirm CI + Package green on windows.
