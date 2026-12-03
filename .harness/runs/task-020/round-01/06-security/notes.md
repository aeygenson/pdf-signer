# Security review, task-020 round 1

Approved for the architect. The review found one nonblocking availability issue. Release acceptance remains with the orchestrator after the CI and Package checks.

## Reviewed

- Reviewed the task diff from `bcf9c70`, the viewer, editing and privacy requirements, both task designs, Python guidelines, the existing PDF raster and whiteout paths, and the feature tests including the tester's additions. The human handoff accepted the 239-line design and the native-call stall risk in round 1.
- PDF text and geometry flow through PyMuPDF and fixed clipboard formats. Text copy emits `text/plain`. Area copy paints onto a raster and emits PNG and Qt native image data. Copy neither passes extracted data to the filesystem, SQL, a subprocess or a network client nor logs it. The copy path adds no credentials, disk files or permission changes. Existing PDF links retain their click path. Selecting link text cancels the pending link click.
- Text copy checks the current whiteout rectangles in canonical coordinates. Area copy draws visible overlays on the raster before publishing it. Tests cover rotated coordinates, clipboard preservation on failure, whiteout omission, and whiteout pixels. The source code and dependency pins for save and export are unchanged. Whiteout remains a visual cover for the purpose of this review. The design records the residual risk when the user changes a whiteout immediately before copying.
- The three added suppressions are narrow and documented under PY-TOOL-2. `page_view.py:186` and `selection_layer.py:24` preserve Qt override names under PY-NAME-6. `tools.py:74` accepts the positional Qt action signal under PY-DEF-3. The dependency declarations and platform constraints are unchanged. There was no earlier Security rejection in the task handoffs.

## Local verification

- `CI=true QT_QPA_PLATFORM=offscreen python -m pytest -q -ra -o cache_dir=/tmp/task020-review-pytest-cache -o faulthandler_timeout=180` passed independently, with 1,067 passed and 21 skipped in 246.68 seconds. Skips covered native platform checks, the real desktop and unavailable network namespaces.
- Focused copy tests and `tests/test_code_quality.py` passed, 60 tests. The gate exercised Ruff lint and format, mypy platform configurations for Linux, Windows and macOS, and the 200-character node ID limit.
- `python -m pip wheel --no-deps --no-build-isolation` passed in a temporary source tree. A Linux PyInstaller build using `packaging/bundle_build.py` also passed. Bundled resource checks, opening a PDF and the frozen DOCX and XLSX export checks passed on Linux offscreen.
- `PYTHONPATH=. QT_QPA_PLATFORM=offscreen python tests/ci_screenshots.py --out <temporary-directory> --expect-platform offscreen` passed with 18 validated PNGs, including both copy modes in light and dark. The project diff passed `git diff --check`. `python -m pip check` found no broken requirements. `python -m pip_audit --version` confirmed pip-audit is unavailable, so no vulnerability audit ran.

## Open

- Medium, `pdf_signer/core/pagetext.py:206`. Hover on a dense PDF page can trigger synchronous native extraction plus full text materialization before the character limit takes effect. The copy gesture can repeat that work because left press clears the cache. The 210,000-character fixture checks rejection within 20 seconds and supplies no evidence of a short GUI latency or bounded peak memory. This task adds the hover-triggered availability exposure. The handoff records it for the architect.
- Remote Linux, Windows and macOS ARM CI and Package status, CI screenshot artifacts, and live desktop clipboard acceptance remain unverified in this review.

Only the two handoff artifacts were written. The project source and tests were reviewed read-only.
