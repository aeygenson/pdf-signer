# Task 019, round 2, developer

## Decision needed

1. Approve an export-side image preflight before any pixel decoding, including decoding inside whiteout bake. The extraction contract in `docs/design/task-019.md:145` describes `page.get_image_info(xrefs=True)` as metadata-only and applies the 50 MP limit afterward. In the installed PyMuPDF 2.2 source, `pymupdf/__init__.py:12372–12411`, this call enables hashing and constructs a `Pixmap` for every referenced page image before returning. A small, valid PDF probe instrumented the real Pixmap constructor and saw xref 5 decoded before the first image metadata was returned. Compressed source size does not bound the decoded pixel allocation. Whiteout bake also hashes images and constructs Pixmaps before export extraction at `pdf_signer/core/bake_audit.py:136–145`, so a check on the baked snapshot alone leaves that path open.

   Recommended answer: specify a metadata and resource preflight on the GUI thread, with a clear failure before bake where an unsafe image or mask would reach its audit. In extraction, inspect resource dimensions and count before any xref lookup that hashes pixels. Require a conservative error for images whose dimensions cannot be checked without decoding before a call that decodes them. Keep the approved architecture, baked snapshot, and whiteout guarantees. Add a regression that observes zero Pixmap constructions for an oversized image. The previous round 2 developer handoff concerned threading and Linux packaging. This is a separate issue about the order of decoding and resource checks within the GUI thread.

## Read and changed

- Read the product design §§3.10, 4 and 5, approved task design, Python guidelines, architecture, acceptance criteria, all earlier task handoffs, and the relevant bake, save, PDF open, packaging, screenshot, and PyMuPDF source.
- Added the five approved exact dependency pins, platform constraints, and licence and architecture entries. Dependencies were installed into a temporary target accessible to the main Python 3.14 venv. The main venv itself is outside the writable workspace.
- Implemented the immutable export content model, four format writers, package verification, atomic output, and the background write worker. Added the bilingual format dialog and light/dark screenshot capture. Writer tests read back the four formats from neutral content and exercise literal spreadsheet cells, cancellation before writing, staging failures and worker thread placement.
- The intermediate full run found that the screenshot subprocess imports the dialog without the temporary dependency target in its Python path. The dialog had been loading the Office packages eagerly through the export package. Office imports now occur when their writers run. The existing screenshot inventory test now requires both new artifacts, bringing the expected count to 14. The focused rerun passed both screenshot tests.

## Checks

- `pip download --only-binary=:all: --no-deps` resolved all five pins for Linux x86-64, Windows x64 and macOS arm64 under CPython 3.14. The macOS lxml wheel is universal2. Installed wheel metadata matched the recorded licences.
- `ruff check pdf_signer tests packaging`, `ruff format --check pdf_signer tests packaging` and `git diff --check` passed.
- `MYPYPATH="$PWD/packaging" mypy pdf_signer tests` passed for 291 files.
- Final Linux suite from this worktree using the main venv, `CI=true PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` with the temporary dependency path: 953 passed, 19 skipped in 189.49s (0:03:09). Skips cover native Windows/macOS, opt-in desktop tests, and namespace isolation unavailable in this sandbox.
- `python -m pytest -q -ra tests/test_code_quality.py tests/test_export_writers.py tests/test_export_dialog.py tests/test_ci_screenshots.py tests/test_i18n.py tests/test_icons.py::test_wheel_contains_bundled_icons` passed 25 checks, including strict mypy for the Linux, Windows and macOS views, the node ID gate, and a source wheel build.
- `PYTHONPATH="$PWD:/tmp/task019-deps" python tests/ci_screenshots.py --out /tmp/task019-shots --expect-platform offscreen` passed and produced `export-dialog-light.png` and `export-dialog-dark.png`.
- Headless LibreOffice opened the generated ODT and ODS. The CSV read-back retained the literal `=1+1`, and the four outputs written with private mode had POSIX mode `0600`.

## Design conflicts settled

- Pending integration: the suffix premise at `docs/design/task-019.md:123–124` does not imply source isolation. `PdfDocument.open` accepts PDF content in a file named `actual-pdf.docx` on Linux, verified with a generated one-page input. Keep the design’s explicit source-preservation guarantee and use the existing Save As approach at `pdf_signer/core/save.py:62–69` to check the resolved path and file identity before writing. Add a regression when wiring the destination dialog.

## Pending

PDF extraction and the GUI stepper, source snapshot and destination integration, extraction and end-to-end acceptance coverage, acceptance document row, frozen-resource check and smoke hook, and native CI and Package runs. Local screenshots were captured offscreen. Native screenshots and bundle size require the orchestrator’s CI. There is no Linux installer build in Package. The approved design and workflow files were left untouched.

## Noticed, not touched

- The existing native namespace probes in `tests/test_convert_isolation.py:54` and `tests/test_convert_libreoffice.py:274` skip under this sandbox.
