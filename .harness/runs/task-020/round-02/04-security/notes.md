# Security review for task-020, round 2

Approved for handoff to the architect. Release acceptance remains with the orchestrator.

## Reviewed

- Read the task diff from `bcf9c70`, the viewer, tool and privacy requirements, the task designs, Python guidelines, and the relevant extraction, rendering, overlay, form, clipboard and test code. Checked earlier handoffs for repeat findings.
- The round 2 fix keeps extracted text across repeated page presses and Escape. Layout replacement, document close and form invalidation drop cached data. Hover over an overlay or resize handle and hover with an armed tool bypass text extraction.
- PDF text is copied as plain text. Area copy publishes PNG and Qt image data after painting live overlays. Current whiteout geometry is checked at text copy time. The rotated-area test verifies that a whiteout covers the underlying raster pixels. Failure paths preserve the previous clipboard. Area output is capped at 25 million pixels and 12,000 pixels per edge.
- The new clipboard paths have no file, command, SQL, network, permission-change or logging sink for PDF content. No new secrets, dependencies, lockfile changes or packaging pin changes were found. Link activation retains its existing path, and a text drag cancels activation.
- Reviewed all three added suppressions under PY-TOOL-2. The two N802 suppressions preserve Qt override names at `page_view.py:186` and `selection_layer.py:24` under PY-NAME-6. The FBT001 suppression at `tools.py:74` documents Qt's positional action signal under PY-DEF-3.

## Local verification

- `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra` passed with 1,069 passed and 22 skipped. Skips covered the CI-only source installer, native platforms, real desktop and unavailable network namespace probes.
- `CI=true QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_acceptance_install_linux.py` passed separately with 1 passed.
- The focused run of the quality, cache, whiteout, area and screenshot tests passed with 22 passed. The gate checked Ruff lint and formatting, mypy for all three target platforms, and the node ID limit. Offscreen capture checked both copy modes in light and dark.
- `python -m PyInstaller` using the pinned Linux build tools, repo hooks and bundled resources built successfully in a temporary directory. Both SVGs were present. The frozen DOCX and XLSX smoke passed using the CI fixture and package validation. The initial invocation failed because the data path was relative to the temporary spec. Retrying with an absolute resource path fixed it.
- `python -m pip check` reported no broken requirements. The project diff passed `git diff --check`. No dependency vulnerability audit ran because pip-audit was unavailable.

## Residual risk and pending acceptance

- The existing round 1 availability finding remains at `pdf_signer/core/pagetext.py:206`. A PDF author can make an initial eligible hover or press stall the GUI by providing a dense page. Native text extraction and full text materialization can happen before the character limit takes effect. The orchestrator accepted that residual risk. The ordinary repeated-press cache defect is fixed.
- Whiteouts are visual covers. Undo or another user action immediately before copying can change which whiteouts are active, as documented in the acceptance notes.
- Remote CI and Package results, CI screenshot artifacts and live desktop clipboard acceptance were outside this local review and remain unverified here.

Only the two inbox artifacts were written. Project source, tests and documentation were reviewed read-only.
