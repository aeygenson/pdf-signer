# Tester, task-015 round 2

Ran (main-checkout venv, QT_QPA_PLATFORM=offscreen, PYTHONPATH=worktree): full suite -> 706 passed, 17 skipped. Gate (ruff, format, mypy) is inside it and passes. `git diff main -- pdf_signer` is empty.
Note: `test_launcher_propagates_mapi_usage_exit` runs `python packaging/launcher.py`, so it needs `pdf_signer` importable (editable install, as in CI/dev). In a venv without it, it fails with ModuleNotFoundError; with PYTHONPATH set it passes. Not a defect.
Read: launcher.py, signing.py, check_pins.py, package.yml, constraints-windows.txt, the A1-A4 design text, developer notes. Skip/silence signs: every `noqa` carries a rule ID and reason (subprocess with fixed argv); the "unfinished" signing.sign() is the intended fail-closed stub, tested.
Mutations in a temp copy (deleted): dropping the main-push `if:` on the Sign step; adding a `secrets.` in another env line; launcher prefix `[1:4]`->`[1:3]`; `diff_pins` ignoring extra pins; removing a pin from constraints-macos; removing `-c` from the workflow install. Each was caught by an existing test.
Not tested (needs native CI/user): PyInstaller/Inno/hdiutil builds, constraint files vs. real pip resolution on Windows/macOS, installed-helper exit code 2, smoke tests, screenshots, Gatekeeper/SmartScreen, Open with, uninstall. No new tests added; coverage of A1-A4 is sufficient.
