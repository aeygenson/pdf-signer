# Tester, round 2 (re-check of the installer isolation fix)
Read: install.sh, uninstall.sh (every python/pip call: `python3.14 -I -m venv`, venv `python -I -m pip` with PIP_NO_CACHE_DIR=1, `python3.14 -I -` for the .desktop file, launcher `-I -m pdf_signer`; uninstall.sh has no Python calls). Trailing whitespace: `grep ' $' docs/architecture.md` is empty.
Ran:
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` -> 29 passed.
- Control: from a dir with a planted pathlib.py, `python3.14 -c 'import pathlib'` imports it (SyntaxError from my plant, proving it is loaded); with `-I` it is not.
- install.sh by absolute path from an unrelated cwd holding planted pathlib, sys, os, site, venv, encodings, sitecustomize, usercustomize, setuptools, wheel modules and a pip package (each would write a marker file), temp HOME, local wheelhouse (real wheels, PIP_NO_INDEX): exit 0, launcher and desktop file created, no marker file written.
- uninstall.sh </dev/null in the same HOME: exit 0; only an empty `.rustup` dir remained (created by the sandbox environment, as security round 2 also saw; not by the scripts).
Not run: real KDE/Wayland, interactive uninstall prompts, mutation testing (only shell scripts changed; no test logic touched). No test files changed.
