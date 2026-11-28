# Security review for task-001, round 2

**Verdict: approved.** The working-directory import issue from rounds 1 and 2 is resolved for the installer and installed launcher. No high or critical finding remains in the reviewed scope.

## Read and checked

- Reviewed the approved design, architecture, task risks, source and tests against the pre-task baseline `6e55dea`. Read the earlier security handoffs and the user's round 2 decision. The launcher, venv creation, pip installation and desktop entry helper all use isolated Python mode. Uninstall has no Python calls. HOME, XDG roots and the toolchain are supplied by the invoking user.
- Traced file picker, local drop, CLI and recent-file paths through the native PDF parser, rendering and search. Found no application-initiated runtime networking, PDF-triggered process launch or embedded credentials. Password literals are test fixtures. Settings use a same-directory temporary file with mode 0600 and atomic replacement. The installer sets the app data directory to 0700. Uninstall gates signature-library deletion on a TTY and an affirmative answer.
- Checked lazy rendering and its bounded cache, GUI-thread MuPDF use, and the absence of Wayland window-position assumptions. The file-size test and entry point remain intact. The flagged `__main__.py` line exits with the app's return code and contains no skip or suppression.
- Reviewed direct pins and licence records. There is no tracked lockfile. The install log confirms that PyMuPDF brings additional transitive packages and that some versions are resolved by pip. Runtime pins are unchanged across the installer fix. The prior security reviews record their upstream changelog and advisory checks. The project and PyMuPDF records identify AGPL, the Qt bindings list LGPL among their licences, and the fonts are recorded as SIL OFL for task 4.

## Ran

- `PYTHONDONTWRITEBYTECODE=1 QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -p no:cacheprovider` returned `29 passed in 0.98s`.
- `.venv/bin/python -m pip --disable-pip-version-check wheel --no-deps --no-build-isolation --no-index --no-cache-dir -w <temp-wheels> <temp-source>` returned `Successfully built pdf-signer` and produced `pdf_signer-0.1.0-py3-none-any.whl`. The source was exported to /tmp to keep build output out of the project. `.venv/bin/python -m pip check` returned `No broken requirements found.` Both shell syntax checks and the project diff whitespace check exited 0.
- Ran `app.main()` offscreen with a generated 120-page PDF passed as a CLI argument, then opened a second generated PDF rotated 90°. Queried “Signing” through the search bar. Both widget grabs succeeded and the process exited 0. Output was `120 pages, first page rotation 0, 120 highlights, widget grab succeeded` and `1 pages, first page rotation 90, 1 highlights, widget grab succeeded`.
- Ran the installer by absolute path from an unrelated directory containing empty `pathlib.py`, `venv.py`, `pip.py` and `pdf_signer.py` files. Used a temporary HOME, a local wheelhouse, `PIP_NO_INDEX=1` and `PATH=/usr/bin:/bin`. Install and desktop validation exited 0. The installed command started offscreen from the same directory and wrote settings, then the smoke-test timeout stopped it. Removed the smoke-generated settings before running noninteractive uninstall to check clean-HOME cleanup. Uninstall exited 0 and a recursive listing of HOME was empty. The previous security review also records an uninstall run that preserved both seeded library files.

## Limits and changes

- `pip-audit` was unavailable on PATH and in the project venv, so no full dependency vulnerability audit ran. Native Wayland/KDE behavior and interactive uninstall prompts were outside this run.
- Only the two requested harness inbox reports changed.
