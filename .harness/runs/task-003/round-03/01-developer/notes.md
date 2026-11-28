# Developer, task-003 round 3

Verdict **approved**. Next role **architect**.

## Read

Reviewed the task design, scan source and dialog, signature menu and library dialog, current-page tracking and PDF renderer, and the earlier handoffs. Round 2 human steps 02 and 15 explicitly require the live-document entry points.

## Changed

- `pdf_signer/ui/signature_menu.py`, `pdf_signer/ui/library_dialog.py`, `pdf_signer/strings/{en,ru}.py` add the two missing entry points with translated labels and document-dependent availability. The toolbar uses the first library person as the default, and Manage uses the selected person. Both can be changed in the scan dialog.
- `pdf_signer/ui/scan_dialog.py` opens the existing scan workflow on the main view's current page and navigates the same document by page number. The prior scan workflow had only a file-backed source.
- `pdf_signer/library/scan_source.py` renders the live authenticated PDF with its display rotation. A bounded preview shows the page and Add renders the selected region at 300 dpi in memory before using the existing cutout pipeline.
- `tests/test_open_document_cutout.py` exercises both entries, a scrolled 90° page, navigation, vector and raster cutouts, owner selection, and the oversized selection guard. The encrypted PDF test rejects any attempt to open a file picker, reopen the PDF, or serialize/save it during the cutout workflow.

## Verification

- Before the fix, `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q tests/test_open_document_cutout.py` failed because the Signature menu entry was missing. The same integration test passed after the fix.
- `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -rs` reported **229 passed in 23.70s**, with zero skipped.
- `/home/alex/code/pdf-signer/.venv/bin/python -m pip --disable-pip-version-check --no-cache-dir wheel --no-deps --no-build-isolation --wheel-dir /tmp .` built the wheel.
- `git diff --check` passed. The project specifies no required formatter or linter command, and Ruff was unavailable. No tests or checks were weakened.
- The live desktop check in Okular and Firefox was outside this run. Reviewers should exercise both live-document entries and trace the selection renderer on an authenticated PDF.

## Design conflicts settled

Round 2 step 15 calls for 300 dpi with bounded memory. A selection requiring more than 25 million pixels at that resolution gets the existing translated size error before rendering. The dialog and selection stay available for a smaller cutout.

## Noticed, not touched

The earlier external-file PDF source still renders at 200 dpi and rejects password PDFs in `pdf_signer/library/scan_source.py` (functions `_pdf_sheet` and `_pdf`). The round 3 handoff sends back only the open-document workflow.
