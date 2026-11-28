# Task 001 · Developer · Round 2

## Read and changed

- Read the approved design, task contract, prior handoffs, both scripts, and viewer tests. The user approved fixing the installer helpers after the earlier launcher fix.
- `install.sh:23`, `:25`, and `:31` now use Python isolated mode for venv creation, pip, and desktop entry generation. Each invocation previously let Python search the caller's working directory. The generated launcher already used isolated mode. `uninstall.sh` has no Python or pip invocations.
- Removed trailing whitespace at `docs/architecture.md:175`. No tests were skipped or weakened. The harness flag on `pdf_signer/__main__.py` refers to the executable entry point, which the CLI smoke check exercised.

## Commands and results

- Ran `bash /tmp/pdf-signer-check-isolation-001.sh` before the patch. The check invoked `/home/alex/code/pdf-signer/install.sh` from a disposable directory with planted `venv.py`, `pip.py`, and `pathlib.py`. It exited 1 with `RuntimeError: PDF_SIGNER_SHADOW_IMPORTED: venv`.
- Repeated the check after the patch, with `PATH=/usr/bin:/bin`, `PIP_NO_INDEX=1`, and the existing local wheelhouse. The build printed `Successfully built pdf-signer` and installed the pinned PyMuPDF 2.2 and PySide6 Essentials 6.12.0. The check found no import markers. `desktop-file-validate` exited 0 and the desktop entry printed `MimeType=application/pdf;`. An earlier run with the inherited PATH left an empty `.rustup` directory. The repeat with the system PATH completed with exit 0.
- Used the freshly installed app's entry point offscreen with a Qt timer to submit `signing` in the search bar. The generated fixtures produced `long.pdf: 120 pages, 120 search highlights, widget grab succeeded.` and `rotated.pdf: 1 pages, 1 search highlights, widget grab succeeded.` A separate `QT_QPA_PLATFORM=offscreen timeout 2 .venv/bin/python -m pdf_signer <long.pdf>` kept the window open until exit 124 and recorded the fixture in recent files.
- `uninstall.sh </dev/null` preserved both seeded library files byte for byte. After removing the test fixtures and their empty signatures directory, a second uninstall left the temporary HOME empty. The check printed `All three shadow modules ignored; temporary HOME empty after uninstall.`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` printed `29 passed in 1.04s`.
- `QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=2 .venv/bin/python -m pytest -q tests/test_viewer.py` printed `5 passed in 0.92s`.
- `bash -n` for each script, ShellCheck for both scripts, and `git diff --check` exited 0.

## Open checks

- Real KDE/Wayland, physical HiDPI, and interactive uninstall confirmations were outside this rerun. The project defines no formatter. No design conflicts or out-of-scope defects were addressed.
- Review focus is the three installer call sites and the absolute-path invocation from an unrelated directory.
