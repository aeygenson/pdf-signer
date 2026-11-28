# Security review, task-005 round 2

**Approved.** No high or critical security findings remain. The installed `xdg-email` can give a configured hook precedence over the pinned KMail or Evolution route. See the medium finding in the handoff.

## Read and checked

- Reviewed the Share change against `3591ff0` and the task start at `b030115`, the relevant design and Python rules, the earlier security rejection and user decisions, the affected document and save flow, the Share implementation and tests, and the installed `xdg-email` script.
- Traced the saved path from document open and save through worker discovery, dispatch, subprocess arguments and clipboard publication. The saved-file record resolves and validates a regular file. The service checks identity again after discovery, and the GUI rechecks it before publishing the clipboard URL. The added identity tests cover resolved symlinks and quoted Cyrillic names, missing paths and directories, and replacement. The user's round-02 decision accepts delayed consumers reopening the original path after the final check under the documented assumptions. That accepted risk remains recorded in the design.
- Reviewed desktop-entry lookup and browser filtering, attachment and D-Bus URI encoding, KDE Connect choice validation and label display, private helper output, and detached launches and timeouts. Share discovery is local. WhatsApp receives a fixed URL, and the PDF is prepared locally for the user's attachment. KDE Connect deliberately passes the PDF to the chosen paired, reachable device. Found no credentials or PDF contents in Share code, fixtures, logs, or error messages. External programs receive the path, as documented.
- The two runner `S603` suppressions cover argument-list launches with `shell=False` under PY-SEC-2. The three `BLE001` suppressions return controlled failures or empty discovery at worker boundaries and omit exception details under PY-ERR-2 and PY-LOG-3. All five have a rule ID and reason under PY-TOOL-2. The two runner skips guard POSIX signal checks on Windows and both ran on Linux. The current Share UI tests have no skip marker.
- The dependency manifest and lockfile diff is empty. `pip-audit` was unavailable on PATH and in the project virtual environment.

## Ran

- With the main checkout virtual environment on PATH, `QT_QPA_PLATFORM=offscreen`, `PYTHONDONTWRITEBYTECODE=1`, `RUFF_NO_CACHE=true`, and a temporary mypy cache, `python -m pytest -q -p no:cacheprovider tests` returned **283 passed in 39.93s**, including Ruff lint, Ruff format, strict mypy, and the three saved-file tests. The first run returned 281 passed and 2 failed because I set `RUFF_NO_CACHE=1`, which Ruff rejected. The corrected full rerun passed.
- `python -m pip --disable-pip-version-check wheel --no-index --no-deps --no-build-isolation <temporary source copy> -w <temporary wheel directory>` built `pdf_signer-0.1.0-py3-none-any.whl`.
- `git diff 3591ff0 HEAD --check -- . ':!.harness'` passed.

## Changed and open

Wrote only these two inbox reports. The hook finding comes from reading the installed helper and the application route. The live KDE/Wayland check with the user's mail client, Telegram, WhatsApp, clipboard, file manager and paired phone remains open.
