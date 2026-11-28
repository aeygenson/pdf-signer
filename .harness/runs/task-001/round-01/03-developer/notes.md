# Task 001 · Developer · Round 1

## Read

- All of `docs/design.md`, `docs/architecture.md`, and `docs/design/task-001.md`.
- The round 1 architect handoff and the user's approval and additions in the human notes.

## Changed

- Created the setuptools project, Python entry point, viewer, settings, translations, and themes under `pdf_signer/`. The window accepts pathless documents and reserves toolbar space for later tools.
- Added user-local scripts and desktop assets in `install.sh`, `uninstall.sh`, and `packaging/`. Recorded the approved pins and licences in `pyproject.toml` and `THIRD_PARTY.md`.
- Updated `docs/architecture.md` to match the code's screen-to-page mapping and the approved Word/LibreOffice task. Added six pytest files. The handoff lists individual files.

## Commands and results

- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` → `21 passed in 0.98s`.
- `QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=2 .venv/bin/python -m pytest -q tests/test_viewer.py` → `5 passed in 0.89s`.
- `.venv/bin/python -m pip --disable-pip-version-check wheel --no-deps --no-build-isolation -w /tmp/pdf-signer-build .` → `Successfully built pdf-signer`.
- `bash -n install.sh`, `bash -n uninstall.sh`, `git diff --check`, and `shellcheck install.sh uninstall.sh` all exited 0. ShellCheck 0.11.0 ran from a temporary copy extracted from its wheel.
- Ran `./install.sh` twice with a temporary HOME containing spaces. The first invocation installed the approved pins. The second reported `Successfully installed pdf-signer-0.1.0` and preserved launcher and desktop-entry hashes. `desktop-file-validate` exited 0.
- Generated separate 120-page and 90° one-page PDFs with PyMuPDF. With `QT_QPA_PLATFORM=offscreen`, started the installed launcher with each path. Both remained open until stopped by `timeout 2s` and recorded the intended file in recent files. Opened each in the installed window, submitted `signing` via the search bar, and called `window.grab()`. Output:

  ```text
  long.pdf: 120 pages, 120 search highlights, widget grab succeeded.
  rotated.pdf: 1 pages, 1 search highlights, widget grab succeeded.
  ```

- Repeated startup with the final source via `.venv/bin/python -m pdf_signer <file>`. Both PDFs appeared in recent files. The Russian locale environment selected and persisted `ru`. Qt emitted an encoding fallback warning because the host lacks a generated Russian locale.
- Ran `./uninstall.sh </dev/null` under the installation HOME after seeding a library and settings. Exit 0. A `find` of files and symlinks returned the three preserved files below, with unchanged hashes:

  ```text
  .config/pdf-signer/settings.json
  .local/share/pdf-signer/library.json
  .local/share/pdf-signer/signatures/sample.png
  ```

## Design conflicts settled

- `docs/design.md:247–248` includes Word/LibreOffice in task 5 and a separate final acceptance pass. Updated the corresponding architecture rows while keeping conversion and editing outside this implementation.
- MuPDF's built-in case-insensitive search only covers ASCII. The viewer uses original matched spellings to locate Cyrillic results through MuPDF. The generated Cyrillic test covers this behavior.
- A high-zoom DPR 2 raster can exceed the cache budget. The viewer normally renders a viewport clip at full resolution in that case. A regression test checks the scale and cache limit.

## Not run and open

- Real KDE/Wayland integration, file-manager “Open With”, and physical HiDPI scrolling remain manual checks. This environment has no display. The tester should focus on thumbnail tracking and cursor-anchored zoom on a real HiDPI display, plus a live system theme change.

## Noticed, not touched

- The approved PyMuPDF wheel declares additional transitive packages. Pip resolves them during install. The project declares only the two approved direct runtime dependencies.
