# Task 002, round 2, architect review

Verdict: approved, next tester.

## Read
- docs/design/task-002.md (tests and risks, Whiteout)
- pdf_signer/core/whiteout.py
- pdf_signer/core/bake.py, the save path
- pdf_signer/ui/save_actions.py (grep)
- the test names in tests/test_whiteout_verification.py
- the developer's round 2 notes and the human decision (round-02/07-human)

## Matches the human decision
- Covered text is collected before redaction (`covered_text`, bake.py:44).
- The saved bytes are audited (`verify_stream_text`). It compares decoded occurrences in page streams, Form XObjects, annotation appearances and metadata/attachment payloads with the occurrences that are visible and extractable outside the whiteouts (`excess = retained - visible`).
- A visible repeat is allowed and raises no question (`test_visible_repeated_text_does_not_require_fallback`).
- Excess retained text raises `WhiteoutFallback` with the affected pages. The UI asks in ru/en (save_actions.py:72). No keeps the edits and writes nothing. Yes rasterizes at 200 dpi, burns the whiteout into the image, bakes the items as vector content and verifies again. If the second pass still fails, it raises `SaveError` (bake.py:85).
- When the fallback would also destroy a detected legitimate repeat, or a payload sits outside a page, the save fails with the edits intact (whiteout.py:188, 212). This is stricter than the design and is reported honestly.
- All five tests the decision asked for exist: clipped shared form, repeated phrase, covered annotation appearance, CV-like PDF with no question, and the prompt. The clipped shared bitmap is covered by the extended test in test_adversarial_bake.py.
- File sizes: whiteout.py is 235 lines. I could not count the others.

## Not run
- This review had no shell, so I did not run the tests myself. The developer's claim of 102 passed (offscreen) is unverified by me. The tester should rerun the full suite.

## Small notes (do not block)
- The Part 0 cause in the developer's notes comes from the round 1 probe.
- The skipped test in test_password_pdf.py is a POSIX mode-bit guard only (per the developer). The tester should confirm that it runs on Linux.
- `_discard_clipped_forms` empties a Form XObject only if the page text and the 200 dpi pixmap digest are unchanged. That is reasonable.
- `rasterize` clears the page's Thumb, PieceInfo and StructParents. This is acceptable for the fallback.

## Still for the user
- A live check on KDE/Wayland with the CV: thumbnails, items, Whiteout, save, rotate/delete, password PDFs.
