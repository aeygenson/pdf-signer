# Architect review, task-002 round 2 (retained previews / whiteout audit)

Verdict: approved, next tester.

Read: the design's "Whiteout retention audit" table, core/whiteout.py (232 lines), core/whiteout_payloads.py (192 lines), bake.py (178), save.py (42), the developer's notes.
- The code matches the table. /Thumb, /PieceInfo and /Alternates are stripped. /Metadata is stripped on whiteout pages. Annotation overlap, optional content and page-owned retained copies use the page-image fallback. A retained document-level copy refuses the save with `save.retained_content`.
- The fallback keeps only the page geometry keys, so no extra dictionary can reach the original content.
- All .py files I checked are under 300 lines.
- The one skip in tests/test_password_pdf.py is a `skipif(os.name != "posix")` guard for POSIX mode bits. It is a platform guard, not a weakened check.

Not run: I have no shell in this role, so I did not run the tests myself. The developer's log reports 116 passed (full suite, offscreen). The tester should rerun it.

Still open: the live KDE/Wayland check of thumbnails and the CV by the user.
