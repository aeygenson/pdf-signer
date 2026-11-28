# Developer verification

## Read and changed

- Read the approved task design, the project design and conventions, the earlier developer and human handoffs, the implementation, and the existing tests. Checked the primary sources linked from the Python guidelines.
- Continued the existing dev-only Ruff and mypy configuration. The pinned Linux wheels work with CPython 3.14. Ruff uses its `py3-none-manylinux` wheel and mypy uses a `cp314` wheel.
- Added the approved bake and whiteout size exceptions. Moved existing raster, library persistence, and UI helpers into focused modules to respect the size test. Kept existing storage data, Qt callbacks, and save and redaction ordering.
- Typed fixtures and test helpers, split two groups of tests by responsibility, and separated composite assertions without dropping any checks. Three existing error tests now match their expected error messages as well as exception types.
- Routed the same visible UI glyphs through both translation tables. Kept the existing Qt string-overload calls where runtime testing disagreed with the published type hints.
- Kept the quality-test skip for a missing module and its subprocess suppression. Both tools were installed and all three cases ran.

## Verification

| Command or comparison | Result |
|---|---|
| `python -m ruff check pdf_signer tests` | 0 findings |
| `python -m ruff format --check pdf_signer tests` | 112 files already formatted |
| `python -m mypy pdf_signer tests` | 0 errors across 112 source files |
| `QT_QPA_PLATFORM=offscreen python -m pytest -q` | 244 passed, 0 skipped |
| `python -m pip wheel --no-deps --no-index --find-links /tmp/pdf-signer-round2.eaaluG/wheelhouse --no-cache-dir .` | Built the wheel with pinned setuptools 82.0.1. `python -m zipfile -t` passed. |
| `pytest --collect-only -q` on main and this worktree | All 241 original cases retained, including parameter sets. Three quality cases added. |
| Existing bake and signature bake tests on main and this worktree | 14 passed in each. All 13 captured bake results and all 11 files read back from disk matched byte for byte after removing only the generated PDF trailer IDs. Raw saved files each had differing generated IDs. |
| Baseline library and Qt tests on main | 55 passed. The corresponding cases also passed in the final suite. |
| File size and `git diff --check` | Passed. Largest Python file has 299 lines. |

Ruff reported 1612 findings at the approved checkpoint. The rule tables attribute relevant findings to the guideline check codes. Some checks serve multiple rules, so the attribution is not additive.

## Design conflicts settled

- The user approved preserving the bake and whiteout function bodies under the complexity and statement checks. Applied the same standing rule to settings validation and its backup sequence. The guideline table records follow-ups.
- Preserved eager library load and recovery at construction, the existing effective logger name for library storage, and propagation of an error when closing the directory after an atomic commit. The user approved the eager-load and directory-close exceptions in round 1.
- Qt stub findings involved real runtime differences, especially PNG format arguments. Kept the calls that match the installed binding. Strict mypy still checks all project code and typed external calls. PyMuPDF untyped methods and pytest-qt untyped wrappers are the only dependency prefixes exempted from the untyped-call check.

## Tester focus

- Recheck byte comparisons with trailer IDs excluded, existing library load and recovery, and the open, sign, and save workflow. The Qt UI tests ran offscreen against temporary fixtures. The user’s live check with their actual library and desktop session remains pending. Windows and macOS runtime checks were outside this run.

## Rule status

Each suppression count is the number of Python lines with a directive. An ok row records the applicable clean check or the review of affected code. Automated findings at the checkpoint appear in the Findings column.

### NAME

| Rule ID | Status | Files touched | Checkpoint findings |
|---|---|---|---|
| PY-NAME-1 | ok | — | — |
| PY-NAME-2 | fixed | `pdf_signer/ui/` (11) · exact paths in handoff or suppression inventory | 33 |
| PY-NAME-3 | suppressed (1) | `pdf_signer/core/whiteout.py` | 1 |
| PY-NAME-4 | ok | — | — |
| PY-NAME-5 | ok | — | — |
| PY-NAME-6 | suppressed (33) | `pdf_signer/ui/` (11) · exact paths in handoff or suppression inventory | 33 |

### STYLE

| Rule ID | Status | Files touched | Checkpoint findings |
|---|---|---|---|
| PY-STYLE-1 | fixed | `./` (1), `docs/` (1), `pdf_signer/` (7), `pdf_signer/core/` (11), `pdf_signer/library/` (8), `pdf_signer/strings/` (2), `pdf_signer/ui/` (35), `tests/` (41) · exact paths in handoff or suppression inventory | — |
| PY-STYLE-2 | ok | — | — |
| PY-STYLE-3 | fixed | `pdf_signer/ui/` (9), `tests/` (12) · exact paths in handoff or suppression inventory | 67 |
| PY-STYLE-4 | fixed | `tests/test_tester_heif_extra.py` | 1 |
| PY-STYLE-5 | ok | — | — |
| PY-STYLE-6 | ok | — | — |
| PY-STYLE-7 | ok | — | — |
| PY-STYLE-8 | suppressed (1) | `pdf_signer/core/fsutil.py` | — |
| PY-STYLE-9 | ok | — | — |

### IMP

| Rule ID | Status | Files touched | Checkpoint findings |
|---|---|---|---|
| PY-IMP-1 | fixed | `pdf_signer/core/` (1), `pdf_signer/library/` (1), `pdf_signer/ui/` (11), `tests/` (10) · exact paths in handoff or suppression inventory | 24 |
| PY-IMP-2 | fixed | `pdf_signer/library/` (4), `pdf_signer/ui/` (26) · exact paths in handoff or suppression inventory | 147 |
| PY-IMP-3 | fixed | `pdf_signer/settings.py` | — |
| PY-IMP-4 | ok | — | — |
| PY-IMP-5 | suppressed (11) | `pdf_signer/core/fsutil.py`, `pdf_signer/library/scan_source.py`, `tests/test_library_private_group.py`, `tests/test_signature_ui.py`, `tests/test_tester_private_group.py` | 10 |

### DOC

| Rule ID | Status | Files touched | Checkpoint findings |
|---|---|---|---|
| PY-DOC-1 | fixed | `pdf_signer/` (7), `pdf_signer/core/` (3), `pdf_signer/library/` (7), `pdf_signer/strings/` (2), `pdf_signer/ui/` (29) · exact paths in handoff or suppression inventory | 397 |
| PY-DOC-2 | ok | — | — |
| PY-DOC-3 | ok | — | — |
| PY-DOC-4 | ok | — | — |
| PY-DOC-5 | ok | — | — |
| PY-DOC-6 | ok | — | — |

### TYPE

| Rule ID | Status | Files touched | Checkpoint findings |
|---|---|---|---|
| PY-TYPE-1 | fixed | `pdf_signer/` (7), `pdf_signer/core/` (17), `pdf_signer/library/` (8), `pdf_signer/strings/` (2), `pdf_signer/ui/` (35), `tests/` (43) · exact paths in handoff or suppression inventory | 648 |
| PY-TYPE-2 | fixed | `pdf_signer/library/model.py`, `pdf_signer/ui/render_queue.py` | — |
| PY-TYPE-3 | fixed | `pdf_signer/core/whiteout_payloads.py`, `pdf_signer/library/model.py`, `pdf_signer/settings.py` | — |
| PY-TYPE-4 | suppressed (14) | `pdf_signer/core/whiteout.py`, `pdf_signer/library/imaging.py`, `pdf_signer/ui/main_window.py`, `pdf_signer/ui/search_bar.py`, `pdf_signer/ui/signature_paint.py`, `pdf_signer/ui/thumbnails.py`, `pdf_signer/ui/tools.py`, `tests/test_open_document_cutout.py`, `tests/test_render_typed.py`, `tests/test_signature_bake.py` | — |
| PY-TYPE-5 | fixed | `pyproject.toml` | — |
| PY-TYPE-6 | ok | — | — |
| PY-TYPE-7 | ok | — | — |

### DEF

| Rule ID | Status | Files touched | Checkpoint findings |
|---|---|---|---|
| PY-DEF-1 | fixed | `pdf_signer/ui/thumbnails.py` | 1 |
| PY-DEF-2 | suppressed (7) | `pdf_signer/` (1), `pdf_signer/core/` (3), `pdf_signer/library/` (1), `pdf_signer/ui/` (7), `tests/` (5) · exact paths in handoff or suppression inventory | 11 |
| PY-DEF-3 | suppressed (24) | `pdf_signer/` (1), `pdf_signer/core/` (2), `pdf_signer/ui/` (13), `tests/` (7) · exact paths in handoff or suppression inventory | 41 |
| PY-DEF-4 | fixed | `pdf_signer/library/storage.py` | — |
| PY-DEF-5 | fixed | `tests/test_bake_save.py`, `tests/test_viewer.py` | 2 |
| PY-DEF-6 | ok | — | — |
| PY-DEF-7 | ok | — | — |
| PY-DEF-8 | fixed | `tests/test_tester_heif_extra.py`, `tests/thumbnail_probe.py` | 2 |
| PY-DEF-9 | ok | — | — |

### ERR

| Rule ID | Status | Files touched | Checkpoint findings |
|---|---|---|---|
| PY-ERR-1 | ok | — | — |
| PY-ERR-2 | fixed | `pdf_signer/core/document.py` | — |
| PY-ERR-3 | fixed | `tests/test_tester_heif_extra.py` | 1 |
| PY-ERR-4 | fixed | `pdf_signer/library/storage.py`, `pdf_signer/settings.py` | 1 |
| PY-ERR-5 | ok | — | — |
| PY-ERR-6 | ok | — | — |
| PY-ERR-7 | fixed | `pdf_signer/core/fsutil.py` | — |
| PY-ERR-8 | suppressed (8) | `pdf_signer/core/document.py`, `pdf_signer/library/storage.py`, `pdf_signer/library/store.py`, `pdf_signer/settings.py`, `pdf_signer/ui/render_queue.py`, `pdf_signer/ui/scan_dialog.py`, `pdf_signer/ui/typed_dialog.py` | 6 |
| PY-ERR-9 | ok | — | — |

### LOG

| Rule ID | Status | Files touched | Checkpoint findings |
|---|---|---|---|
| PY-LOG-1 | suppressed (1) | `pdf_signer/library/storage.py`, `tests/thumbnail_probe.py` | 1 |
| PY-LOG-2 | ok | — | — |
| PY-LOG-3 | ok | — | — |
| PY-LOG-4 | ok | — | — |
| PY-LOG-5 | ok | — | — |

### SEC

| Rule ID | Status | Files touched | Checkpoint findings |
|---|---|---|---|
| PY-SEC-1 | suppressed (1) | `tests/scan_factory.py` | — |
| PY-SEC-2 | suppressed (3) | `tests/test_code_quality.py`, `tests/test_library_storage_security.py`, `tests/test_thumbnail_pixels.py` | 3 |
| PY-SEC-3 | suppressed (2) | `tests/test_library_store.py`, `tests/test_links.py` | 2 |
| PY-SEC-4 | suppressed (3) | `tests/test_password_pdf.py`, `tests/test_whiteout_adversarial3.py`, `tests/test_whiteout_side_channels.py` | — |

### PRJ

| Rule ID | Status | Files touched | Checkpoint findings |
|---|---|---|---|
| PY-PRJ-1 | fixed | `./` (1), `docs/` (1), `pdf_signer/` (7), `pdf_signer/core/` (11), `pdf_signer/library/` (8), `pdf_signer/strings/` (2), `pdf_signer/ui/` (35), `tests/` (41) · exact paths in handoff or suppression inventory | — |
| PY-PRJ-2 | ok | — | — |
| PY-PRJ-3 | suppressed (16) | `pdf_signer/core/` (1), `pdf_signer/strings/` (2), `pdf_signer/ui/` (3), `tests/` (7) · exact paths in handoff or suppression inventory | 101 |
| PY-PRJ-4 | ok | — | — |
| PY-PRJ-5 | ok | — | — |
| PY-PRJ-6 | ok | — | — |
| PY-PRJ-7 | fixed | `pyproject.toml` | — |

### DES

| Rule ID | Status | Files touched | Checkpoint findings |
|---|---|---|---|
| PY-DES-1 | ok | — | — |
| PY-DES-2 | ok | — | — |
| PY-DES-3 | ok | — | — |
| PY-DES-4 | ok | — | — |
| PY-DES-5 | suppressed (3) | `tests/` (20) · exact paths in handoff or suppression inventory | 66 |
| PY-DES-6 | ok | — | — |

### TOOL

| Rule ID | Status | Files touched | Checkpoint findings |
|---|---|---|---|
| PY-TOOL-1 | fixed | `README.md`, `pyproject.toml`, `tests/test_code_quality.py` | — |
| PY-TOOL-2 | fixed | `docs/python-guidelines.md` | — |
| PY-TOOL-3 | fixed | `pyproject.toml` | — |
| PY-TOOL-4 | ok | — | — |

## Legacy exceptions and follow-ups

| Rule ID | Existing behavior retained | Follow-up |
|---|---|---|
| PY-DEF-2 | Bake and whiteout functions keep their existing processing and verification sequence. | Split both definitions in a security-reviewed rewrite. |
| PY-DEF-2 | Settings path validation and backup ordering stay together. The library permission integration scenario keeps its existing ordered checks. | Review these routines and scenarios when the corresponding storage flows are revised. |
| PY-DEF-4 | `Library()` still loads or recovers the library eagerly. | Preserve the existing constructor contract for callers. |
| PY-ERR-2 | `PdfDocument.open` closes the PDF on a broad caught failure and immediately re-raises it. Ruff recognizes this cleanup pattern. | Covered by the existing failure paths. |
| PY-ERR-7 | `atomic_write_bytes` can still propagate a directory-close error after replacement. | Handle post-commit close failure like the existing post-commit sync warning in the later rewrite. |
| PY-PRJ-3 | RUF001 is exempt in the translation tables for intentional Cyrillic and typography. | The existing translation parity test covers the keys and format arguments. |
| PY-TYPE-5 | Untyped PyMuPDF and pytest-qt calls use dependency-scoped exclusions. Qt stub mismatches use inline code-specific suppressions. | Recheck stub exceptions when the pinned dependencies change. |

## Inline suppression inventory

Existing and new directives are listed with their current file and line. Ruff and mypy checked for unused directives. The inherited Ruff configuration also documents E501, TRY003, and the test-specific docstring and assert exemptions.

| Rule ID | Location | Directive | Reason |
|---|---|---|---|
| PY-DEF-2 | `pdf_signer/core/bake.py:34` | `noqa: C901, PLR0915` | Preserve the bake sequence pending a security-reviewed rewrite. |
| PY-DEF-2 | `pdf_signer/core/whiteout.py:139` | `noqa: C901, PLR0915` | Preserve the whiteout audit pending a security-reviewed rewrite. |
| PY-DEF-2 | `pdf_signer/settings.py:35` | `noqa: C901` | Preserve settings validation and backup sequencing pending a security-reviewed rewrite. |
| PY-DEF-2 | `tests/test_editing_ui.py:50` | `noqa: PLR0915` | Keep this existing integration scenario and its ordered assertions together. |
| PY-DEF-2 | `tests/test_library_private_group.py:22` | `noqa: PLR0915` | Keep this existing integration scenario and its ordered assertions together. |
| PY-DEF-2 | `tests/test_open_document_cutout.py:21` | `noqa: PLR0915` | Keep this existing integration scenario and its ordered assertions together. |
| PY-DEF-2 | `tests/test_scan_ui.py:17` | `noqa: PLR0915` | Keep this existing integration scenario and its ordered assertions together. |
| PY-DEF-3 | `pdf_signer/core/document.py:158` | `noqa: FBT001, FBT002` | Preserve the positional public flag. |
| PY-DEF-3 | `pdf_signer/core/render.py:12` | `noqa: FBT001` | Preserve the positional public flag. |
| PY-DEF-3 | `pdf_signer/themes.py:42` | `noqa: FBT003` | Qt's property value is positional-only. |
| PY-DEF-3 | `pdf_signer/ui/main_window.py:87` | `noqa: FBT003` | Keep Qt's positional flag. |
| PY-DEF-3 | `pdf_signer/ui/main_window.py:232` | `noqa: FBT001` | Preserve the existing positional callback signature. |
| PY-DEF-3 | `pdf_signer/ui/main_window.py:241` | `noqa: FBT001` | Qt delivers the checked state positionally. |
| PY-DEF-3 | `pdf_signer/ui/overlay_interaction.py:98` | `noqa: FBT001, FBT002` | Preserve the existing positional callback signature. |
| PY-DEF-3 | `pdf_signer/ui/overlay_interaction.py:279` | `noqa: FBT001` | Preserve the existing completion callback signature. |
| PY-DEF-3 | `pdf_signer/ui/overlay_items.py:97` | `noqa: FBT001` | Preserve the existing positional callback signature. |
| PY-DEF-3 | `pdf_signer/ui/page_view.py:286` | `noqa: FBT001` | Preserve the existing positional callback signature. |
| PY-DEF-3 | `pdf_signer/ui/password_dialog.py:11` | `noqa: FBT001` | Preserve the existing password prompt interface. |
| PY-DEF-3 | `pdf_signer/ui/scan_preview.py:11` | `noqa: FBT001` | Preserve the existing preview constructor. |
| PY-DEF-3 | `pdf_signer/ui/settings_dialog.py:63` | `noqa: FBT003` | Qt's blockSignals argument is positional-only. |
| PY-DEF-3 | `pdf_signer/ui/settings_dialog.py:65` | `noqa: FBT003` | Qt's blockSignals argument is positional-only. |
| PY-DEF-3 | `pdf_signer/ui/settings_dialog.py:82` | `noqa: FBT003` | Qt's blockSignals argument is positional-only. |
| PY-DEF-3 | `pdf_signer/ui/settings_dialog.py:87` | `noqa: FBT003` | Qt's blockSignals argument is positional-only. |
| PY-DEF-3 | `pdf_signer/ui/text_editor.py:35` | `noqa: FBT003` | The existing completion callback takes a positional flag. |
| PY-DEF-3 | `pdf_signer/ui/text_editor.py:40` | `noqa: FBT003` | The existing completion callback takes a positional flag. |
| PY-DEF-3 | `pdf_signer/ui/tools.py:59` | `noqa: FBT001` | Preserve the existing positional callback signature. |
| PY-DEF-3 | `tests/test_password_pdf.py:75` | `noqa: FBT001` | Match the patched password prompt callback. |
| PY-DEF-3 | `tests/test_thumbnail_panel.py:113` | `noqa: FBT003` | Qt receives the wheel inversion flag positionally. |
| PY-DEF-3 | `tests/test_viewer.py:59` | `noqa: FBT001, FBT002` | Match PdfDocument.render so the test can instrument the existing entry point. |
| PY-DEF-3 | `tests/test_viewer.py:234` | `noqa: FBT003` | Qt receives the wheel inversion flag positionally. |
| PY-DEF-3 | `tests/thumbnail_probe.py:99` | `noqa: FBT003` | Qt receives the wheel inversion flag positionally. |
| PY-DES-5 | `tests/test_adversarial_bake.py:169` | `noqa: PT017` | The test also permits direct success, so an exception is optional. |
| PY-DES-5 | `tests/test_adversarial_bake.py:170` | `noqa: PT017` | The test also permits direct success, so an exception is optional. |
| PY-DES-5 | `tests/test_adversarial_bake.py:171` | `noqa: PT017` | The test also permits direct success, so an exception is optional. |
| PY-ERR-8 | `pdf_signer/core/document.py:64` | `noqa: TRY301` | Share the open failure cleanup. |
| PY-ERR-8 | `pdf_signer/core/document.py:66` | `noqa: TRY301` | Share the open failure cleanup. |
| PY-ERR-8 | `pdf_signer/library/storage.py:94` | `noqa: TRY301` | Oversize and parse failures use the same existing recovery path. |
| PY-ERR-8 | `pdf_signer/settings.py:68` | `noqa: TRY004, TRY301` | Malformed JSON shape goes through the existing backup handler. |
| PY-ERR-8 | `pdf_signer/ui/render_queue.py:136` | `noqa: TRY301` | Use the same render failure bookkeeping as a rasterization error. |
| PY-ERR-8 | `pdf_signer/ui/render_queue.py:143` | `noqa: TRY301` | Use the same render failure bookkeeping as a rasterization error. |
| PY-ERR-8 | `pdf_signer/ui/scan_dialog.py:286` | `noqa: TRY301` | Reuse the existing translated dialog warning path. |
| PY-ERR-8 | `pdf_signer/ui/typed_dialog.py:160` | `noqa: TRY301` | Reuse the existing translated dialog warning path. |
| PY-IMP-5 | `pdf_signer/core/fsutil.py:16` | `noqa: PLC0415` | POSIX-only module used on the POSIX branch. |
| PY-IMP-5 | `pdf_signer/core/fsutil.py:17` | `noqa: PLC0415` | POSIX-only module used on the POSIX branch. |
| PY-IMP-5 | `pdf_signer/library/scan_source.py:26` | `noqa: PLC0415` | Probe AVIF support on demand. |
| PY-IMP-5 | `pdf_signer/library/scan_source.py:31` | `noqa: PLC0415` | Probe the optional HEIF codec on demand. |
| PY-IMP-5 | `pdf_signer/library/scan_source.py:177` | `noqa: PLC0415` | Load Pillow only for phone image decoding. |
| PY-IMP-5 | `pdf_signer/library/scan_source.py:183` | `noqa: PLC0415` | Import only for HEIF decoding. |
| PY-IMP-5 | `tests/test_library_private_group.py:25` | `noqa: PLC0415` | Import POSIX-only modules after pytest applies the platform guard. |
| PY-IMP-5 | `tests/test_library_private_group.py:26` | `noqa: PLC0415` | Import POSIX-only modules after pytest applies the platform guard. |
| PY-IMP-5 | `tests/test_tester_private_group.py:20` | `noqa: PLC0415` | Import POSIX-only modules after pytest applies the platform guard. |
| PY-IMP-5 | `tests/test_tester_private_group.py:21` | `noqa: PLC0415` | Import POSIX-only modules after pytest applies the platform guard. |
| PY-IMP-5 | `tests/test_tester_private_group.py:83` | `noqa: PLC0415` | Import POSIX-only modules after pytest applies the platform guard. |
| PY-LOG-1 | `tests/thumbnail_probe.py:117` | `noqa: T201` | JSON on stdout is the thumbnail probe output consumed by pytest. |
| PY-NAME-3 | `pdf_signer/core/whiteout.py:17` | `noqa: N818` | Preserve the existing exception name used by the save flow. |
| PY-NAME-6 | `pdf_signer/ui/main_window.py:274` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/main_window.py:279` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/main_window.py:283` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/overlay_items.py:104` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_item.py:38` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_item.py:48` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_item.py:53` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_item.py:58` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_item.py:68` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_view.py:69` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_view.py:78` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_view.py:138` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_view.py:145` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_view.py:152` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_view.py:159` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_view.py:166` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_view.py:261` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/page_view.py:276` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/scan_preview.py:23` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/scan_view.py:55` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/scan_view.py:67` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/scan_view.py:73` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/scan_view.py:78` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/scan_view.py:84` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/signature_menu.py:109` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/signature_menu.py:116` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/signature_menu.py:120` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/signature_menu.py:127` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/signature_paint.py:109` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/text_editor.py:32` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/thumbnail_delegate.py:29` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/thumbnails.py:50` | `noqa: N802` | Qt override. |
| PY-NAME-6 | `pdf_signer/ui/thumbnails.py:93` | `noqa: N802` | Qt override. |
| PY-PRJ-3 | `pdf_signer/core/datefmt.py:37` | `noqa: RUF001` | Accept Cyrillic date tokens. |
| PY-PRJ-3 | `tests/test_bake_save.py:61` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_editing_ui.py:103` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_editing_ui.py:244` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_editing_ui.py:245` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_hand_fonts.py:29` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_hand_fonts.py:32` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_overlay_model.py:40` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_overlay_model.py:43` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_overlay_model.py:61` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_overlay_model.py:65` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_overlay_model.py:95` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_render_typed.py:11` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_signature_bake.py:102` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_signature_ui.py:84` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-PRJ-3 | `tests/test_signature_ui.py:254` | `noqa: RUF001` | Preserve the Cyrillic or typographic test data. |
| PY-SEC-1 | `tests/scan_factory.py:30` | `noqa: S311` | Use a fixed seed for reproducible paper texture in tests. |
| PY-SEC-2 | `tests/test_code_quality.py:24` | `noqa: S603` | Tool and arguments are fixed above. |
| PY-SEC-2 | `tests/test_library_storage_security.py:189` | `noqa: S603` | Run a fixed test probe with the current interpreter. |
| PY-SEC-2 | `tests/test_thumbnail_pixels.py:25` | `noqa: S603` | Run a fixed test probe with the current interpreter. |
| PY-SEC-3 | `tests/test_library_store.py:173` | `noqa: S108` | This literal is test data and is never opened. |
| PY-SEC-3 | `tests/test_links.py:63` | `noqa: S108` | This literal is test data and is never opened. |
| PY-SEC-4 | `tests/test_password_pdf.py:19` | `noqa: S105` | Synthetic fixture text used exclusively by tests. |
| PY-SEC-4 | `tests/test_whiteout_adversarial3.py:13` | `noqa: S105` | Synthetic fixture text used exclusively by tests. |
| PY-SEC-4 | `tests/test_whiteout_side_channels.py:12` | `noqa: S105` | Synthetic fixture text used exclusively by tests. |
| PY-STYLE-8 | `pdf_signer/core/fsutil.py:179` | `noqa: PTH105` | Keep the existing replacement call at the commit boundary. |
| PY-TYPE-4 | `pdf_signer/core/whiteout.py:296` | `type: ignore[no-any-return]` | PyMuPDF leaves the serialized bytes return untyped. |
| PY-TYPE-4 | `pdf_signer/library/imaging.py:19` | `type: ignore[call-overload]` | Qt accepts str and rejects the stub's bytes on this overload. |
| PY-TYPE-4 | `pdf_signer/library/imaging.py:85` | `type: ignore[arg-type]` | Qt accepts str for the format in this binding. |
| PY-TYPE-4 | `pdf_signer/ui/main_window.py:103` | `type: ignore[assignment]` | Keep the existing window action registry that shadows the Qt method. |
| PY-TYPE-4 | `pdf_signer/ui/search_bar.py:90` | `type: ignore[override]` | Preserve the existing search navigation method that shadows QWidget.move. |
| PY-TYPE-4 | `pdf_signer/ui/signature_paint.py:33` | `type: ignore[arg-type]` | Qt accepts str for the format in this binding. |
| PY-TYPE-4 | `pdf_signer/ui/signature_paint.py:49` | `type: ignore[arg-type]` | Qt accepts str for the format in this binding. |
| PY-TYPE-4 | `pdf_signer/ui/thumbnails.py:99` | `type: ignore[override]` | Preserve the existing required role argument on this Qt callback. |
| PY-TYPE-4 | `pdf_signer/ui/tools.py:114` | `type: ignore[arg-type]` | Style controls supply their matching field name and value. |
| PY-TYPE-4 | `tests/test_open_document_cutout.py:76` | `type: ignore[call-overload]` | Runtime Qt accepts str for the buffer format. |
| PY-TYPE-4 | `tests/test_render_typed.py:18` | `type: ignore[arg-type]` | Qt accepts str for the PNG format. |
| PY-TYPE-4 | `tests/test_render_typed.py:36` | `type: ignore[arg-type]` | Qt accepts str for the PNG format. |
| PY-TYPE-4 | `tests/test_render_typed.py:40` | `type: ignore[arg-type]` | Qt accepts str for the PNG format. |
| PY-TYPE-4 | `tests/test_signature_bake.py:131` | `type: ignore[arg-type]` | Qt accepts str for the PNG format. |

## Noticed, not touched

No additional out-of-scope defects recorded.
