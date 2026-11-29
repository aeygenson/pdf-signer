# Architect review, task-007 round 1

Verdict: approved, next tester.

## What I read
- Design `docs/design/task-007.md`, the developer's notes, and the code and tests below.
- Core: `forms_save.py` (read in full), `save_actions.py` (read in full).
- Checked by search only: the form module line counts, the 17 `form.*` string keys in en and ru, logging calls in the form modules, and the form test names.

## Checked against the design
- All steps are present. The core is split as designed: model, read, forms, write, fonts, appearance, layout, save, undo. The UI has `form_actions`, `form_editors`, `form_layer` and `page_visibility`. The sample generator and PDF are in `examples/`.
- Every new form file is 292 lines or less.
- All 17 `form.*` keys exist in both `en.py` and `ru.py`.
- `SaveActions.write` asks for confirmation when `signed_count()` is non-zero. It uses `form.sig_flatten_warning` when flattening. Cancel returns False.
- `save_as(flatten=True)` uses the `_flat` default name and goes through `write`.
- `prepare_forms` prunes orphan fields. The flatten path checks that no widgets remain and raises `SaveError("save.failed")` if any do.
- Logging in the form modules is one debug line with a count only.
- The tests cover each area the design lists: rotated rects, tab order, XFA notice, permissions, JS left untouched, /Sig unchanged, flatten pixels, deleting all field pages, no form data in logs, UI click and undo, Tab across a rotated page, and the sig warning.
- The silenced checks are legitimate. Each one is a Qt override (N802) or a positional Qt boolean (FBT001), and each has a stated reason. The `RUF001` on the Cyrillic test string is also fine.

## Differences from the design (accepted)
1. `select_form_pages` saves and restores the catalog `AcroForm` and JS keys around `select()`. The pinned PyMuPDF drops them otherwise. This follows the design's intent.
2. Ordinary save refuses, with a translated error, a whiteout that would need page rasterization on a page with widgets. The design did not cover this case. It fails safely and a test covers it. Please mention it in the live-check notes.
3. `_materialize_unsigned_signatures` is an extra step for rotated pages, added so the flattened render matches. It is covered by a test.
4. A radio group can have a hidden member that shares the selection. This is handled and tested.

## Not run
I have no shell in this role, so I did not run the test suite or the ruff/mypy gate. The developer reports 318 passed, with ruff and mypy clean. The tester should confirm this.

## For the tester
- Run the full suite and the gate.
- Run the offscreen UI tests.
- The user's live check on KDE/Wayland (Firefox and Okular showing Cyrillic, then "Save flattened copy as…") is still open. It is the last step of the task.
