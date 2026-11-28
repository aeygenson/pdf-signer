# Tester, task-002 round 2

Read: the whiteout.py/bake.py/save_actions.py changes, tests/test_whiteout_verification.py, the developer notes.
The skipped test in test_password_pdf.py is a POSIX-mode-bit platform skip only; the full run skips nothing on Linux.

Ran (venv python, QT_QPA_PLATFORM=offscreen):
- full suite: 102 passed before my test; 107 passed with my new file.
- New tests/test_whiteout_adversarial2.py (5 tests, all pass): Cyrillic whiteout on pages rotated 0/90/270 (text gone from page text and decoded streams, rotation kept); partial-overlap whiteout removes only the covered word; an AES-256 encrypted source with a clipped shared form, after the 200 dpi fallback, saves with no encryption and no leftover phrase.

Not done: mutation checks in a temp copy (skipped for time); no live KDE/Wayland run.
Open: nothing found.
