# task-019 (round 1): library choice, needs your decision (no code, no design file yet)

Read: docs/design.md 3.10, docs/architecture.md (deps table), pyproject.toml. Current runtime deps: PySide6-Essentials, PyMuPDF 2.2 (AGPL), Pillow, pillow-heif. All pinned exactly.
Facts below about third-party packages are from my knowledge, not checked online (no network step here). Wheel availability for Python 3.14 on Windows, macOS arm64 and Linux must be checked by the developer before the pin; if a wheel is missing, the fallback applies.

## Split of the work
- Extraction (text blocks, images, tables) always uses PyMuPDF, which we already have: `page.get_text("dict")`, `page.find_tables()`, image extraction. No new dependency for that.
- Only the writing of the four formats is in question.

## Candidates
| # | Option | Licence (AGPL-3.0 compatible?) | Maintenance | Size | Wheels cp314 | Quality | Run time needs |
|---|---|---|---|---|---|---|---|
| A | **python-docx + openpyxl** (docx, xlsx) + **own small ODF writer** on stdlib `zipfile` (odt, ods) | MIT, MIT: yes. ODF code is ours | both active. | python-docx is pure Python but needs `lxml` (binary, about 5-10 MB per platform) and `typing_extensions`. openpyxl is pure Python (+ `et-xmlfile`), about 1 MB | lxml ships wheels for all three platforms (to check for 3.14) | Word and Excel open the files reliably; paragraphs, images, tables, cells are simple APIs | nothing external |
| B | **Only own writers** (docx, xlsx, odt, ods as XML in `zipfile`) | ours | ours | 0 new MB | n/a | Smallest install, no new dependency. Risk: Word or Excel may reject a file our XML got slightly wrong, and we can only test with read-back by libraries plus LibreOffice in CI | nothing |
| C | **odfpy** for ODF (with A) | Apache-2.0 and GPLv2+ dual; fine | last release 2020, effectively unmaintained | pure Python, small | pure Python, so yes | OK for simple text/table/image, clumsy API | nothing |
| D | **pdf2docx** | GPL-3.0: can be combined with AGPL-3.0, but heavy | active-ish | pulls opencv-python-headless, numpy, fonttools (about 60-100 MB more) | opencv for 3.14 uncertain | Best layout fidelity for docx only. No xlsx, odt or ods. | nothing |
| E | **LibreOffice** `soffice --headless` (PDF opened in Draw, saved as docx/odt; or via a docx made by A and converted to odt/ods) | MPL, not linked | active | 0 in app, but LO is a big install | n/a | PDF import into Writer gives text boxes, not paragraphs; no tables to xlsx. Only useful to turn docx/xlsx into odt/ods | LO must be installed, and the user said it is only used for import today |

## Recommendation: A, fallback B
- Add `python-docx` and `openpyxl` as exact-pinned runtime deps (MIT). Write odt/ods ourselves: ODF "flat" content is small (text:p, table:table, draw:frame with image, ZIP with mimetype first and manifest). That avoids the unmaintained odfpy and avoids LibreOffice at export time.
- Fallback if a wheel for 3.14 is missing on some platform, or the PyInstaller build gets too big: B (own writers for docx and xlsx too). The extraction layer stays the same, only the writers are swapped, so the design does not depend on the choice.
- PyInstaller: lxml needs a hidden-import check, openpyxl and python-docx carry template data files (docx default template, collected by the pyinstaller hooks or `collect_data_files`). The developer must run the built-app smoke test with an export.
- Not recommended: D (size and docx only), E (LO required, poor structure).

## Questions (answer "yes" to accept my recommendation on all)
1. New dependencies: python-docx and openpyxl (exact pins, MIT), plus own ODF writer. Yes?
2. Whiteout. In this app a whiteout is a visual cover, not redaction, so the text under it still exists in the file. My recommendation: export works from the document **as currently shown** (including unsaved edits), but text, images and table cells whose box is covered by a whiteout (at least 50% of the area) are left out of the export, so what you see is what you get. The covered text is still not guaranteed to be removed (partly covered words, text in images), so the export dialog shows a one-line warning: "Whiteout is not redaction; covered content may still appear." and docs say so. The alternative is export from the file on disk only (simple, but unsaved changes are missing and the covered text would always appear). Accept the recommendation?
3. Limits for hostile PDFs (same style as the viewer): at most 500 pages, at most 200 MB source file, at most 2,000 images and 50 tables per export, 60 s time limit with cancel, work in a worker thread, output written atomically with the same file permission rules as saving. Accept?
4. "Layout is approximate": shown as a note in the export dialog (ru and en) and in docs/acceptance.md. Accept?

When you answer, the next step is mine: write docs/design/task-019.md (<= 250 lines) for your approval.
