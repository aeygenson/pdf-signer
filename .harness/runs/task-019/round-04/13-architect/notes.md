Review, round 4 (developer's DACL fix): approved.

Read: pdf_signer/core/fsutil.py (atomic_write_bytes), windows_export.py (create_overwrite_stage, DACL comparison), writer.py (passes preserve_windows_dacl=True).
- An overwrite on Windows stages a file in the same folder, compares its DACL with the destination's, and fails with PermissionError if they differ. It refuses non-regular files and reparse points.
- A new destination is renamed (not replaced), so a destination that appears after staging makes the rename fail.
- This stays inside the design: same permission rules as saving, atomic write, no partial file.
- The Windows branch can only be checked on the Windows CI run. I did not run anything.
