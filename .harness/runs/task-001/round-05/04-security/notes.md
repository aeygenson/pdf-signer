# Task 001 security review, round 5

**Verdict: approved.** No high or critical finding remains in the reviewed scope.

## Read and checked

- Read the approved design, architecture, task risks, the project changes from `6e55dea` through `b7bcd2d`, and the earlier security handoffs. The previous working-directory import issue is addressed by isolated Python mode in the installer and installed launcher.
- Traced the file picker, drag and drop, CLI and recent files through the PDF parser, search, rendering and settings. The viewer has no application-initiated network path. PDF links use an explicit left click and a strict Qt URL parse before handoff to the desktop handler. Local file, launch and JavaScript links are covered by the blocked-link tests. The tooltip escapes the document-supplied address. No embedded credentials surfaced in the project diff.
- Reviewed atomic settings replacement, private settings modes, installer path quoting, and the TTY plus affirmative answer required for signature-library deletion. HOME, XDG roots and toolchain are supplied by the invoking user.
- Reviewed the design risk controls. MuPDF runs on the GUI thread. Page rendering is lazy, with viewport clipping and cache limits. The thumbnail tests cover size limits, persistence and viewport changes. The viewer avoids Wayland window-position control. The flagged `__main__.py` line exits with the application's return code, and the 300-line check still runs.
- The direct runtime pins match user approval and have stayed fixed since task implementation. The installed wheel metadata shows Shiboken pinned by PySide6 Essentials and libraries including NumPy, ONNX Runtime, layout and 4LLM pulled in transitively by PyMuPDF. Several transitive versions are resolved at install time. There is no tracked lockfile. Reviewed the licence records and earlier release-note checks. Fonts are a later deliverable.

## Commands and results

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider` → `37 passed in 1.35s`. The 120-page test found three “Signing” highlights and verified that the rotated match had a rotated highlight.
- Generated a 120-page PDF and a one-page PDF rotated 90°. Ran `timeout 3s .venv/bin/python -m pdf_signer <file>` offscreen with temporary settings for each file. Both processes stayed open until the expected timeout (124). The recent-file list recorded both PDFs. Settings directory and file modes were `700/600`.
- `.venv/bin/python -I -m pip wheel --no-cache-dir --no-deps --wheel-dir <temp-wheels> <temp-source>` → `Successfully built pdf-signer`. The source was exported from HEAD to /tmp. `.venv/bin/python -I -m pip --no-cache-dir check` → `No broken requirements found.` Both `bash -n` checks and the project diff whitespace check exited 0.
- Ran `bash install.sh` then `bash uninstall.sh </dev/null` from the exported source with an empty temporary HOME and default XDG paths. Both exited 0. The recursive listing contained no files and one empty `.rustup` directory, also seen in an earlier online run. Its creator was not traced.
- A second temporary-HOME install and launcher run from an unrelated directory with same-name `venv.py`, `pip.py`, and `pdf_signer.py` files passed. `desktop-file-validate` exited 0, the app data directory was mode `700`, and the installed launcher stayed open offscreen until timeout (124). After seeding `library.json` and a `signatures` directory, `bash uninstall.sh </dev/null` exited 0 and preserved them. The only files were `.config/pdf-signer/settings.json` and `.local/share/pdf-signer/library.json`. This run set `RUSTUP_HOME` outside the temporary HOME.

## Limits

- `pip-audit` was absent from PATH and the venv, so no dependency vulnerability scan ran. Native Wayland/KDE interaction, real desktop URL dispatch, and affirmative interactive uninstall prompts were not exercised. The automated links test intercepted Qt's desktop handoff.
- Only the two requested harness inbox reports were written.
