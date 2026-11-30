# Tester, task-015 round 1

Ran (main checkout venv, QT_QPA_PLATFORM=offscreen): full suite `pytest -q` -> 695 passed, 17 skipped. test_code_quality (ruff, format, mypy) passes.
Read: doctypes.py, signing.py, bundle_build.py, launcher.py, pdf-signer.iss, existing packaging tests.
Weakening signs checked: all `noqa` have rule ID and reason (subprocess with separate args, AppKit selector names). "Unfinished" is signing.sign() deliberately failing closed (only reached when all secrets are set); tested. launcher.py is a 5-line entry point.
Mutations in a temp copy (deleted): signing all->any, LSHandlerRank Alternate->Default, PrivilegesRequired=lowest->admin: each caught by an existing test.
Not tested (needs real CI/user): PyInstaller build on Win/macOS (incl. `--add-data` with `:` on Windows paths), Inno compile, smoke test, Gatekeeper/SmartScreen, Open with, uninstall. I have no network or those OSes.
No new tests added; coverage of the design promises looked sufficient.
