# Task 001 · Developer · Round 2

## Read

- Read the full approved design, the task-001 contract, the architecture, the user's round 1 approval, and the previous handoffs. Checked the installer, uninstaller, Python entry point, and viewer tests against the findings.

## Changed

- `install.sh` generates a launcher that runs the venv Python with `-I -m pdf_signer`. Previously Python looked in the current directory before the installed package.
- `install.sh` runs pip with `PIP_NO_CACHE_DIR=1`. An intermediate run with only `--no-cache-dir` still populated the temporary HOME's pip cache through the build-dependency installer. The environment variable reaches that subprocess too.
- `docs/architecture.md` §9 records the two installer changes. No tests or checks were weakened or skipped. The harness flagged the executable statement in `pdf_signer/__main__.py` in round 1. That file contains the module entry point, and the installed-launcher checks below exercise it.

## Commands and results

- Baseline, using the unmodified installer from `git archive HEAD` and a disposable HOME. From an unrelated directory with an empty `pdf_signer/__init__.py`, `timeout 3 "$HOME/.local/bin/pdf-signer" long.pdf` returned 1 with `No module named pdf_signer.__main__; 'pdf_signer' is a package and cannot be directly executed`. The uninstall cleanup assertion returned 1 and listed `.cache/pip/http-v2`.
- Final, in a fresh HOME with spaces. Ran `PIP_NO_INDEX=1 PIP_FIND_LINKS=file://<temporary-wheelhouse> ./install.sh` twice with real dependency wheels. Pip reported `Successfully built pdf-signer` and installed PyMuPDF 2.2, PySide6 Essentials 6.12.0 and pdf-signer 0.1.0. The repeat install preserved the launcher, desktop file and icon hashes. `desktop-file-validate` exited 0, and the entry contained `MimeType=application/pdf;`.
- Repeated the baseline launcher check after the fix, from the same directory with the empty same-named package. Both `long.pdf` and `rotated.pdf` stayed open until `timeout` returned 124, and the corresponding file appeared first in the recent list after each invocation.
- With `QT_QPA_PLATFORM=offscreen`, used the installed application's `main()` and a Qt timer to submit `signing` through the search bar and grab the window. The PDFs were generated with PyMuPDF, with 120 pages in the first and a 90° page rotation in the second. The check exited 0 and printed:

  ```text
  long.pdf: 120 pages, 120 search highlights, widget grab succeeded.
  rotated.pdf: 1 pages, 1 search highlights, widget grab succeeded.
  ```

- `./uninstall.sh </dev/null` exited 0. Only `.config/pdf-signer/settings.json`, `.local/share/pdf-signer/library.json` and `.local/share/pdf-signer/signatures/sample.png` remained, with unchanged hashes. Removed those test fixtures and repeated uninstall. The same cleanup assertion that failed on the baseline printed `Temporary HOME empty after uninstall` and exited 0.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` → `29 passed in 0.92s`.
- `QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=2 .venv/bin/python -m pytest -q tests/test_viewer.py` → `5 passed in 0.82s`.
- `.venv/bin/python -m pip --disable-pip-version-check wheel --no-deps --no-build-isolation -w <temporary-build-dir> .` → `Successfully built pdf-signer`. Both shell syntax checks, ShellCheck and `git diff --check` exited 0. The project specifies no mandatory formatter.

## Not run and open

- Final dependency installation used the local wheelhouse. Real KDE/Wayland integration, physical HiDPI scrolling and the interactive uninstall prompts were not checked. The tester should repeat the launcher check from an unrelated directory and confirm the filesystem after uninstall.
- No design conflicts settled. No out-of-scope changes.
