# Task 002 developer, round 2

Verdict: **needs_human**. The latest decision requires both document-wide absence of covered text and preserving searchable text on other pages. Those requirements conflict when another page legitimately contains the same text.

1. When the same text is visible and extractable on an unaffected page, may the verifier allow that occurrence while removing the covered occurrence and any hidden retained copies? I recommend that rule. If absence across the whole file is required, the save must leave the target and edits intact when verification still fails after rasterizing the affected page. Preserving a visible duplicate and returning a file that contains no such text cannot both succeed.

## Read and observed

- Read the task design, the relevant product and architecture sections, the prior security handoffs, the latest human decision, the bake and save paths, and the adversarial and password tests. Round 1 Security found a retained shared image stream (`core/bake.py:55` in that revision). Round 2 added an image-stream check (`core/bake.py:38` in this checkout). Round 2 Security found the equivalent leak through a shared Form XObject. The human decision adds both document-wide verification and preservation of unaffected pages.
- Reproduced this with an offscreen Python heredoc using PyMuPDF 2.2 and the real `bake` function. A 100 × 100 donor page places “Sample word” at (10, 60). Two output pages call `show_pdf_page` on the same donor. Page 2 additionally contains “Keep me”. Whiteout covers (8, 46, 88, 67) on page 1. With page 2's form shifted down 150 pt, output page extraction was `['', 'Keep me']` and the original phrase's hex encoding remained in a decoded stream. With no shift, it was `['', 'Sample word\nKeep me']` and the decoded-stream check again matched. The clipped fixture shows the current leak. The visible fixture shows the decision needed for the general rule.
- The recorded thumbnail bisect from round 1 measured a 20 × 17 logical item rectangle in IconMode at DPR 1.5 even after the delegate began reporting 276 × 382. The item geometry stayed at label size after asynchronous decoration. Removing the grid or changing the pixmap DPR tag did not resolve it. The current ListMode delegate reserves the cell and paints the DPR-tagged pixmap directly.

## Changed

- Removed two trailing spaces from `pdf_signer/resources/fonts/DejaVu-LICENSE.txt`.
- The approved fallback and the generic verifier remain open pending the decision above. The current save path still retains the hidden form data in the reproduced case.

## Ran

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -p no:cacheprovider` → `91 passed in 7.31s`. This includes the thumbnail pixel checks and all four POSIX plaintext staging cases. The existing platform skip protects only the mode-bit test on platforms lacking POSIX mode bits.
- `git diff --check 29847e8 -- pdf_signer tests docs THIRD_PARTY.md` → no output.
- `setuptools.build_meta.build_wheel('dist')` with the same Python from a temporary copy of the working source → `Verified pdf_signer-0.1.0-py3-none-any.whl`. ZIP inspection confirmed the font and licence are present and nonempty.

## Checks still open

- Fallback acceptance checks remain pending. Check the clipped shared form, a visibly repeated phrase, clipped shared bitmaps, and annotation appearances once the preservation rule is decided.
- KDE/Wayland on the user's CV was unavailable in this offscreen session. The project specifies no required formatter or linter command.

## Noticed, not touched

None.
