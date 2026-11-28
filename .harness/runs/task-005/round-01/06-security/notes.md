# Security review, task-005 round 1

**Rejected.** A pathname replacement can make Share hand a different file to a launcher. The new Share flow relies on the existing document model's pathname. The model does not bind that pathname to the bytes displayed in the editor.

## Read

- Reviewed the task diff from `b030115` and the preceding baseline `3591ff0`, the design and its Risks section, the human's KDE Mail decision, the Python guidelines, the Share backend and UI modules, and the affected document and save code. Read the Share tests and the installed `xdg-email` routing logic. There are no earlier security rounds.
- Traced filenames into process arguments, encoded compose and D-Bus values, and the clipboard. Checked desktop entry lookup, desktop helper selection, paired device IDs and labels, translated failure handling, and log fields. The checked Share code contains no credentials or document payload logging. Launcher output is discarded or captured privately, and exceptions crossing the worker boundary omit traceback text that could contain paths.
- Checked the documented process, desktop, and confinement risks. The code uses detached GUI processes, bounded waits off the GUI thread, validated KDE Connect device IDs, percent-encoded D-Bus values, and Flatpak Telegram file forwarding. The translated Wayland hint tells the user to paste before closing the app. Live desktop behavior remains open.
- Reviewed all flagged suppressions. The two `S603` sites in `runner.py` use argument lists with `shell=False` (PY-SEC-2). The three `BLE001` sites in `service.py` and `share_worker.py` convert exceptions into translated failure or empty discovery results and redact exception details (PY-ERR-2, PY-LOG-3). Each suppression has a rule ID and a reason on the same line (PY-TOOL-2). Both runner skips are Windows-only guards around POSIX signal probes and ran on Linux. The current UI test file has no skip marker.
- The dependency and lockfile diff is empty. `pip-audit` is absent from PATH and the project virtual environment.

## Ran

- `python -m pytest -q -p no:cacheprovider tests` with the project virtual environment and `QT_QPA_PLATFORM=offscreen` → **275 passed in 41.05s**. The suite ran Ruff lint, Ruff format, and strict mypy.
- `python -m pip --disable-pip-version-check wheel --no-index --no-deps --no-build-isolation <temporary source copy> -w <temporary wheel directory>` → built `pdf_signer-0.1.0-py3-none-any.whl`.
- `git diff 3591ff0 --check -- . ':!.harness'` → passed.
- Temporary files and a recording backend reproduced the substitution. After the fake original's directory entry was replaced after discovery, Share accepted its path and handed the mock target the replacement file and its different bytes. No desktop program or transfer was invoked.

## Changed and still open

Only the two inbox reports were written. The file identity issue and the mail routing mismatch are in the handoff. The user's live KDE/Wayland attachment, file manager, clipboard, and phone checks were outside this offscreen run.
