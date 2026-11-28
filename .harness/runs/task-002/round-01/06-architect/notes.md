# Architect review, task-002 round 1

Verdict: approved. Next: tester.

## Read
- docs/design/task-002.md, the developer's notes.md and the human's design decisions.
- Code: core/bake.py, core/save.py, core/document.py (password open), ui/password_dialog.py.
- Grep of ui/ for confirm_discard, undo_stack and the password dialog.
- Line counts of all .py files.

## Findings
- Every step of the design has its files, and the interfaces match the design: `bake`, `save_pdf`, `verify_pdf`, `SaveError` keys, `PdfPasswordError`, `open(path, password)`.
- No new dependency was added.
- Whiteout uses redaction before overlays are drawn, as the user decided.
- Fonts are subset natively with `subset_fonts`. This was allowed by user decision 3.
- Every .py file is under 300 lines; the largest is `main_window.py` at 284.
- The password is used only inside `open` and is not stored on any object.
- The unsaved-changes prompt is wired into close and open_pdf (`main_window.py:175`, `main_window.py:272`).

## Differences from the design, not behaviour-changing (the developer recorded them)
- Save as keeps the same-file guard and relies on the file dialog's overwrite confirmation. If adding `.pdf` changes the target, the UI asks again.
- The save is refused with `save.pending_redactions` when the page already has redaction annotations.
- A failure of the directory fsync after the replace is only logged.

## Not run
- I have no shell in this role, so I did not run the tests. The developer reports `pytest -q` → 81 passed. The tester must re-run it.
- The tester should check in particular that the thumbnail pixel tests fail on pre-fix code (recorded in round-03 notes) and pass now, and the rotated-page bake tests.

## User live check (KDE/Wayland, his CV)
- Thumbnails at several panel widths, Ctrl+wheel, hide/show.
- Place Latin and Cyrillic text, a date, a check, a cross and a whiteout; Save as `_signed.pdf`; open it in Okular/Firefox and compare position and size.
- Rotate and delete a page and save.
- Open a password PDF and a restricted PDF.
