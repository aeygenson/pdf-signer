# Tester, task-002 round 2

## Read
Round 2 developer notes and diff of pdf_signer/core/bake.py; tests/test_adversarial_bake.py, tests/test_password_pdf.py (skip marker).

## Ran
- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -p no:cacheprovider` -> 91 passed in 7.45s.
- Skipped test: `skipif(os.name != "posix")` on the 0600 mode test only; legitimate (POSIX mode bits).
- Own probes (scratch scripts in $TMPDIR, not added to the repo): whiteout over an image on a 1-page / 2-page PDF with distinct images, full and partial cover -> all save OK (no false refusal). Whiteout on a page whose image is shared with another page (same xref) -> save refused with `save.retained_image`.

## Observation (not a rejection)
A logo/image repeated on several pages (same xref) and covered by a whiteout on one page cannot be saved at all: the other pages legitimately still use the original bitmap, so the retained-image check refuses. It is a clear, localized error, loses nothing, writes nothing and is covered by a test; the developer documented it as the cautious reading. Worth a user decision later if real documents hit it.

## Not done
No mutation run in a temp copy; live KDE/Wayland check not possible here.
