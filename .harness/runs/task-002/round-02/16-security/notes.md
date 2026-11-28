# Task 002, round 2 security review

**Verdict `needs_human`.** The remaining findings share the retained-content root cause already escalated in this task. A recipient can inspect the saved PDF's original operators or metadata and recover covered data.

## Findings from code inspection

- **High**, `pdf_signer/core/bake.py:127`. A word or identifier converted to outlines can share a painted vector path with a mark outside the Whiteout. The selected MuPDF mode keeps paths crossing the boundary, and the final audit checks text and images. The covered outlines can therefore survive under the white fill with a successful save. Use the approved raster fallback or verify that the retained path geometry contains only the portions outside the rectangle.
- **High**, `pdf_signer/core/whiteout_payloads.py:158`. The word-boundary expression ignores a covered identifier embedded in a longer metadata value. A document Info subject or XMP field containing the same identifier with an adjacent letter can survive unchanged. The surrounding value should not exempt a covered identifier from the metadata audit.
- **High**, `pdf_signer/core/whiteout_payloads.py:179`. The claimed accessibility audit covers PDF object strings, while page and form streams are exempt from payload scanning. The separate stream audit at `whiteout.py:79` counts glyph traces. A literal accessibility replacement string in a marked-content property inside a retained stream can therefore survive when the marked content paints a path and produces no glyph trace. Audit inline marked-content properties or fall back when those properties cannot be verified.

## Earlier decisions and recommendation

Round 1 step 08 rejected retained scan pixels in a shared image and permissive decrypted staging. The current writer and POSIX tests address the staging issue. Round 2 step 04 escalated hidden text in a shared Form XObject. Steps 05 and 07 reaffirmed real removal and authorized 200 dpi fallback while preserving visible, extractable duplicates. Round 2 step 11 escalated a retained unredacted thumbnail. Step 12 reaffirmed the same guarantee and asked to close the class. The developer's step 13 strips previews and audits more object types, but still accepts output based on a list of recognized representations. The design now explicitly describes limits for transformed copies. That limitation and the remaining findings need a user decision before release.

Recommend keeping the removal guarantee and having the developer establish a fail-closed boundary around retained page operators and metadata. Use the existing confirmed fallback where it can remove unverifiable content and refuse the save while an unverifiable copy remains. Accepting the documented limitation would require changing the guarantee and the user-facing removal claims.

## Checked

- Inspected the task diff from `29847e8`, the product and architecture sections, the task design and risks, and earlier review and human handoffs. Reviewed PDF and password entry, links, output path checks, temporary files, encryption verification, and the Whiteout audit across previews, private data, metadata, images, annotation appearances and popups, hidden layers, outline and document strings, attachments, and orphaned objects. No new dependency pin or lockfile changes. The flagged skip guards a POSIX mode-bit assertion and all four cases ran here.
- Read the thumbnail developer's pixel bisect. The default IconMode cached a label-sized row before its async icon arrived. The user confirmed the thumbnail fix live in round 1 step 04.
- Created only the two requested harness output files.

## Commands and results

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -p no:cacheprovider tests/test_thumbnail_pixels.py` → 5 passed in 4.44s. An initial attempt with system Python returned `No module named pytest`.
- Same virtualenv command without the test path → 124 passed in 8.69s.
- In a temporary source copy from `git archive HEAD`, `/home/alex/code/pdf-signer/.venv/bin/python -m pip wheel --no-build-isolation --no-deps --no-index --wheel-dir "$work/wheels" "$work"` → built `pdf_signer-0.1.0-py3-none-any.whl`. `unzip -l` confirmed the bundled font and licence. `python -m pip check` from the same virtualenv → no broken requirements.
- `git diff --check 29847e8 -- . ':!.harness'` → passed.

## Checks pending

The findings above are from source inspection. The existing suite does not cover these cases. No dependency vulnerability scan ran because `pip-audit` was unavailable on PATH and in the virtualenv. No new KDE/Wayland or CV check ran in this offscreen review.
