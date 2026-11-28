# Security review for task-001, round 1

Verdict **rejected**. Return to the developer to isolate imports in the installed launcher.

## Findings

- **High** — `install.sh:28` starts the absolute venv Python with `-m pdf_signer`. Python searches the working directory first. Someone who can supply files in a directory where the user invokes the launcher can substitute the app or its imports and gain code execution with the user's permissions. The user can trigger this by running the installed command from a shared or extracted document directory. The document argument is independently quoted. Use the venv interpreter with `-I -m pdf_signer` or invoke the venv's installed console script by absolute path. Verify resolution from an unrelated working directory containing a harmless same-name package. This launcher is new in task 1. [Python 3.14 command-line documentation](https://docs.python.org/3.14/using/cmdline.html)
- **Low** — `install.sh:24` enables pip's default cache. The tester's temporary-HOME run left `.cache` after uninstall. On a clean HOME the requested cleanup excludes that cache. Use pip's `--no-cache-dir` during installation so uninstall can leave unrelated caches alone.

## Read and checked

- Read the full approved design, architecture, task risks, human approval, and the task diff from `6e55dea` through `28ace79`. No earlier security rejection exists. Reviewed the CLI, local file URLs, file picker, recent paths, document parsing, raster queue, search, settings, and install/uninstall boundaries. No app-initiated runtime networking, PDF-triggered shell evaluation, or application secrets were identified in the reviewed source. Passwords in tests are fixture values.
- Settings writes use a temporary file in the destination directory, explicit mode 0600, and replacement. The installer sets the application data directory to 0700. Noninteractive uninstall preserved both library entries in the tester log. The scripts assume user-controlled HOME and XDG roots, including any symlinked parent directories.
- Reviewed the task risks. The headless suite exercises lazy rendering, and the renderer and search use the Qt GUI thread. No window positioning assumption surfaced. The Qt APIs used are supported by the pin. The repo and PyMuPDF licence records agree on AGPL.
- The harness's one-line skip signal for `pdf_signer/__main__.py` is not an actual skip or suppression. The module imports `main` and exits with its return value.
- Checked local metadata and upstream release notes. No lock file is tracked. PyMuPDF 2.2's wheel itself brings in layout, 4LLM, NumPy, ONNX Runtime and other dependencies, as the prior install log confirms. These are transitive requirements, and several are resolved without exact pins. The direct pins match the human approval. The current THIRD_PARTY table lists direct dependencies and Shiboken, with fonts deferred to task 4. Qt has a newer patch release. The reviewed VectorImage and Qt5Compat advisories concern APIs outside this viewer path. These release and advisory checks were limited in scope. [PyMuPDF changelog](https://pymupdf.readthedocs.io/en/latest/changes.html) · [Qt 6.12.1 release](https://www.qt.io/blog/qt-6.12.1-released)

## Ran

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q` → `29 passed in 0.99s`.
- `.venv/bin/python -m pip --disable-pip-version-check wheel --no-deps --no-build-isolation --no-index --no-cache-dir -w "$audit_tmp/wheels" "$audit_tmp"` against a source copy in /tmp → `Successfully built pdf-signer`, producing `pdf_signer-0.1.0-py3-none-any.whl`.
- `.venv/bin/python -m pip check` → `No broken requirements found.` `bash -n install.sh && bash -n uninstall.sh` → exit 0.
- A wheel installed into a temporary directory plus a harmless empty local package confirmed the resolution order using `importlib.util.find_spec("pdf_signer")`. Default resolution selected the working-directory package. With `-P`, resolution selected the installed copy. No local package code was executed.
- Opening a named pipe ending in `.pdf` under a two-second timeout returned `PdfOpenError: error.invalid` without timing out.

## Prior evidence and limits

- Read tester log entries showing the offscreen `app.main()` runs exited 0 with 120 pages, 120 hits and 120 highlights, then one rotated page, one hit and one highlight. The log shows install and uninstall exit 0 and lists the remaining cache and preserved library. I did not repeat those full runs.
- `pip-audit` was unavailable on PATH and in the project venv. No full vulnerability audit, interactive uninstall prompt, or native Wayland/KDE display check was run.
- No project source or test files changed. Only these two harness inbox reports were written.
