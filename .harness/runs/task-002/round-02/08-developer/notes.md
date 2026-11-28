# Task 002, round 2, developer

## Read

- Task design in `docs/design/task-002.md`, product and architecture sections, earlier task 002 handoffs, and the final human decision in round 2.
- Save and atomic-write paths, overlay and PDF models, and existing bake, password and thumbnail checks. The existing password-test skip concerns POSIX mode bits only. The full suite ran on POSIX and reported zero skipped tests.

## Cause and changes

- `pdf_signer/core/bake.py` could serialize a clipped Form XObject still referenced by another page after garbage collection. Page extraction hid the text, while decoding the retained form recovered it. Covered annotations had a separate rendering and attachment path and survived page-content redaction.
- `pdf_signer/core/whiteout.py` audits serialized page and Form streams against visible, extractable occurrences outside whiteout. It checks retained annotation appearance and image objects through the bake path. When a clipped form can be emptied without affecting rendered pixels or page extraction, the updated candidate is audited again. A visible repeat stays searchable.
- `pdf_signer/ui/save_actions.py` prompts in English or Russian for the affected pages. No keeps the edited document and leaves the destination untouched. Yes rasterizes original content at 200 dpi, burns the whiteout into the image, bakes the added items as vector content, and reruns verification before the atomic write.
- Added `tests/test_whiteout_verification.py` and extended the existing shared bitmap test in `tests/test_adversarial_bake.py` to inspect the bytes after fallback.
- Thumbnail cause from the round 1 developer probe, which was not rerun as a bisect in this turn. The asynchronous icon inherited the IconMode uniform-size layout cached from the page number before the image arrived. At DPR 1.5 the item was 20 × 17 logical pixels despite a 404 × 412 grid. Changing the pixmap DPR did not fix it. The implemented ListMode delegate reserves the full cell up front and paints the DPR-tagged pixmap directly. The round 1 human handoff records the live KDE/Wayland approval.

## Commands and results

- `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q tests/test_whiteout_verification.py` before the fix, after correcting the fixture setup. **2 failed, 1 passed in 0.05s**. The clipped form and covered annotation did not raise.
- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_whiteout_verification.py`. **11 passed in 0.50s**.
- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -p no:cacheprovider`. **102 passed in 8.33s**, including offscreen panel pixel probes, password and atomic-write tests, and the 300-line guard.
- Built a wheel from a temporary source copy with `setuptools.build_meta.build_wheel("dist")`. ZIP inspection verified the whiteout module and both bundled font files. Output: `Verified pdf_signer-0.1.0-py3-none-any.whl`.
- `git diff --check` passed. No formatter or linter command is configured.

## Design conflicts settled

- The round 2 human decision controls the handling of repeated text. The verifier permits extractable visible occurrences outside the whiteouts and rejects excess retained occurrences. If fallback would also destroy a detected legitimate repeat, or a detected retained payload is outside a page, the save fails with the edits intact. A page image cannot safely resolve those cases.

## Open

- Live whiteout, editing and save checks on the user's CV were outside this offscreen run. In review, check that clipping, page ownership of shared resources, and re-verification after a confirmed fallback match the decision. Coverage exercises PDF text operations interpreted by MuPDF and decoded text in recognized metadata and attachment streams. The run did not test arbitrary data formats embedded in PDFs.

## Noticed, not touched

- None.
