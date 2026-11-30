# Tester, task-014 round 1

Ran (Linux, repo .venv, offscreen, PDF_SIGNER_REQUIRE_LIBREOFFICE=1): full suite 3 times: 677 passed, 17 skipped each time. ruff check, mypy: clean (the code-quality test is in the suite).
Flaky test: `test_conversion_kills_children_and_removes_workspace[exit]` 25 isolated runs, all passed. The share-UI test passed in 3 suite runs.
Weakened-check signs reviewed: the share_ui "skip" is just the existing platform skip, not new. The 3 noqa in macos_bridge.py carry a rule ID and a reason (PY-ERR-2, PY-TYPE-3). Fine. `except A, B:` is valid on Python 3.14 (project target).
Read the tests: macOS tests cover ugly paths (spaces, Cyrillic, quotes, $(), backticks, semicolon) as argv, Yahoo on mac, mail-bundle rules, main-thread bridge, timeouts.
Mutation (temp copy, deleted): dropping `--` from Finder reveal argv -> test_macos_reveal_apps_and_yahoo fails. Good.
Not run: native macOS/Windows tests, the DMG installer on real macOS, Cocoa screenshots (need CI); Mac live check is deferred to the user.
No issues found.
