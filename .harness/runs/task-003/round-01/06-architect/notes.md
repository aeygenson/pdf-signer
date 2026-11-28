# Architect review, task-003 round 1

Read: design, the developer's notes, `bake.py`, `bake_image.py`, the file list and the line count of every `.py` file.
Not run: the test suite. I have no shell in this role. The developer's log says 170 passed.

- All 9 steps are present: fonts, imaging and typed render, store, scan core, SIGNATURE overlay and bake, placing UI, typed and Manage dialogs, scan dialog.
- Every `.py` file is under 300 lines. The largest are `store.py` (294) and `main_window.py` (284).
- No new dependency. `settings.json` and `pyproject.toml` are untouched.
- 8 fonts are bundled, each with its `OFL.txt`. Marck Script, Bad Script, Caveat and Great Vibes cover all 66 Cyrillic letters, so the "at least 4" requirement is met.
- `bake_image.py` reuses one xref per library item and raises `SaveError("save.failed")` when the PNG is missing.
- The skipped test in `tests/test_library_store.py` is only the POSIX-mode test (`skipif os.name != "posix"`). That is legitimate.
- The developer changed the design in the places the user approved: signed angle correction, ID length, minimum size of tall initials.

## For the tester
- Check the `rotate=item.turn` mapping with the corner-colour test on turns 0, 90, 180 and 270.
- Check that an extremely narrow cut-out gives a clear error (design deviation noted by the developer).

## For the user's live check, after the reviews
- HiDPI menu on KDE: ordinary and long Cyrillic labels, arrows and Enter.
- Typed and real-scan signatures and initials for both people. Four cut-outs from one sheet.
- Restart and check the library persisted.
- Sign the CV and a PDF form, including a 90° page. Move, resize, undo, save, open in Okular and Firefox.
- Check that there is no white box, that edges are sharp in print preview, and that the position is right.
