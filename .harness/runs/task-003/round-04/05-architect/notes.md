# Task 003 final review (architect, round 4)

**Approved, but it goes to you for the live check (design step 7).**

## What I checked
- Design `docs/design/task-003.md` against the harness facts, the tester's and security's round-4 notes. Library, typed and scan creation, placing, and baking with an alpha mask are all built. Eight OFL handwriting fonts are bundled, each with its licence file.
- Security's run: 241 tests pass with zero skips, and the wheel builds. I did not re-run the tests myself.
- No new runtime dependency beyond the pins you authorized in round 2.

## Open, accepted
- Medium, `pdf_signer/settings.py:57`. This is old task-1 code: settings are read with an unbounded `read_text`. A FIFO or symlink left at the settings path by a broken restore could stall startup. It is narrow and not part of task 003's design. Worth a small follow-up task.

## What you should check (live, KDE/Wayland)
1. Create typed signatures "Alex Eygenson" and "Алекс Эйгенсон" and initials A.E. / А.Э. Try several fonts and both colours. Cyrillic names should list only fonts that have the letters.
2. Scan a sheet signed with a real pen and open it in "From image". Cut four items from it, one with a deliberately skewed sheet. Compare the preview on the checkerboard and on white, and adjust the slider on a shadowed photo.
3. Put the wife's items under "Жена". Restart the app and check everything is still there. Set a hotkey.
4. Sign your CV and a PDF form, using both the menu and hotkeys 1-4. Move, resize, undo. Save as `..._signed.pdf`.
5. Open the result in Okular and Firefox, zoom in and use print preview. There should be no white box, the edges should be sharp, and the position should be right. Repeat on a page rotated by 90 degrees.

If anything fails, send it back with what you saw.
