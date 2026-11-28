# Tester, round 2 (whiteout retention audit)

Read: pdf_signer/core/whiteout.py, whiteout_payloads.py, bake.py (whiteout part), tests/test_whiteout_side_channels.py.

Ran (project venv /home/alex/code/pdf-signer/.venv, QT_QPA_PLATFORM=offscreen):
- Full suite before my change: 116 passed.
- Added tests/test_whiteout_adversarial3.py (8 tests: rotated pages 0/90/270, outline title, annotation Contents, catalog XMP, document Info, two-page whiteout keeping unrelated text). All pass; the helper follows the real WhiteoutFallback -> raster_pages rebake.
- Full suite after: 124 passed (see command output in the run).
- Mutation (temp copy of HEAD, outside the project, deleted): made _apply_whiteouts a no-op. The new test for the second-page case failed with WhiteoutFallback; the other probes still pass because the page-image fallback removes the text. Expected, not a gap.

Not run: no live KDE/Wayland check (user does that); no other mutations (audit code is dense, one build is cheap but I limited to one).
Skipped test in tests/test_password_pdf.py (flagged by harness) was handled in earlier rounds; not reopened.

Open: nothing found. No issues.
