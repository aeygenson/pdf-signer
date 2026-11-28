# Tester notes, task-003 round 1

## Ran
- Full suite (offscreen Qt, isolated HOME/XDG, venv /tmp/claude-1000/v): 170 passed, 23 s, before my additions.
- My new tests/test_tester_adversarial.py: 11 passed. It covers:
  - Font inventory checked independently with pymupdf. 8-10 fonts, 4 with Cyrillic, and the `cyrillic` flag matches the font files. An OFL.txt sits next to each font, and each family is listed in THIRD_PARTY.md.
  - Hostile library.json (traversal ids, wrong types, a 100k name, binary garbage). The app does not crash, PNG files are untouched, nothing is written outside the data dir, and adding items still works afterwards.
  - Deleting a person removes their PNGs.
- Existing tests already cover the rest of the design:
  - Typed: transparent, tight crop, at least 600 px wide, Latin and Cyrillic, with font filtering.
  - Scan: generated rotated, shadowed sheet, several cutouts from one sheet.
  - Library: persistence, atomic writes, modes (the POSIX-only skipif is a legitimate guard), recovery.
  - Bake: reopened PDF checked for rectangle within 2 pt, soft mask, original background kept around the ink, sharpness, all rotations.
  - UI: menu and hotkeys.

## Weakened-check flag
- The one skip in tests/test_library_store.py:88 is `os.name != "posix"` for mode bits. It did not skip on this Linux run. Fine.

## Not done
- Mutation check on a temporary copy: skipped. The tests assert concrete values (pixel colours, rectangles, ids), so I judged this low value.
- Live checks on KDE/Okular/Firefox with a real scan are left to the user.

No defects found.
