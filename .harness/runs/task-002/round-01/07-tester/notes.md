# Tester notes, task-002 round 1

## Ran
- `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -p no:cacheprovider` (the worktree has no venv of its own, I used the main repo's, which imports the worktree's `pdf_signer`): **81 passed** before my change, **85 passed** after adding my file.
- This includes the pixel thumbnail test (subprocess probe at dpr 1, 1.5, 2: height/width within 10%, centring, growth with width, hide/show, Ctrl+wheel, window resize, larger/smaller, highlight frame, label, landscape), the bake position tests on 0/90/180/270 and cropbox pages, the atomic-failure tests, the password tests, the UI save/prompt/page tests and the 300-line check.

## Added
- `tests/test_adversarial_bake.py` (4 tests): after a bake that has text and a whiteout on page 1, an untouched page keeps its text, fonts (Times, Courier, Helvetica), link, highlight annotation, TOC and metadata. A whiteout over part of a line removes only that word and leaves its neighbours, and the pixels are white. A restricted AES-256 file with a user password: wrong password flagged `wrong=True` (also for an empty password), and the baked output has no `/Encrypt`, no password bytes and full permissions. The password is not kept as an attribute of `PdfDocument`.
- All 4 passed on first correct run. My first two failures were bugs in my own test (page index; clip including antialiased neighbours), not in the code.

## Mutations (in a temporary `git archive` copy, since deleted)
- `rotate=item.turn` -> `rotate=0` in bake: `test_baked_positions_redaction_and_subset` fails.
- Removed the page-count check from `verify_pdf`: `test_atomic_failures_keep_target[verify]` fails.
- Whiteout `PDF_REDACT_TEXT_REMOVE` -> `NONE`: three tests fail, two of them mine.
All three were caught.

## Not tested
- Real KDE/Wayland HiDPI display: only offscreen at scale factor 1, 1.5, 2. The user must re-check the thumbnails and the CV live.
- Windows/macOS (task 6).
- I did not verify the architect's claims beyond reading `bake.py` and `save.py`; the behaviour above is what I ran.

## Open
No defects found. Security review next (password handling, atomic write, file paths).
