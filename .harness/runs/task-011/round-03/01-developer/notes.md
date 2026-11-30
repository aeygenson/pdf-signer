# Task 011 round 3 developer

## Read

- Read the approved task 010 and 011 designs, architecture and Python guidelines, the earlier handoffs, and the round 2 human rejection. Checked the source and the failed-step logs from GitHub run 46361788582.

## Changed

- `.github/workflows/ci.yml:86` installs the exact `build-system.requires` entries before editable installation so the no-isolation wheel test can import its backend. The macOS step refreshes Homebrew metadata after the first failure and retries the cask once. A failed retry fails the step with an explicit diagnostic. Verified the setup-python v6.2.0 and upload-artifact v6.0.0 SHA pins and their Node.js 24 metadata in the first-party repositories.
- `.github/workflows/ci.yml:111` and `docs/run-from-source.md:78` use and describe verbose pytest output with a three-minute hard per-test timeout. Pytest emits the stalled test ID and stack before exiting. The full-suite step has 20 minutes and the job has 40 minutes.
- `tests/test_ci_screenshots.py:14` sets the checkout working directory and import path in the child environment. `tests/test_share_e2e.py:15` limits all three xdg-email integration cases to Linux because they exercise the Linux backend and its helper scripts.
- The Windows traceback ends in the save error dialog. `pdf_signer/core/document.py:58` reads PDF data into memory on Windows so the open MuPDF document does not hold a source handle across atomic replacement. It retains the path and existing authentication and file-identity checks. `tests/test_document.py:14` checks the Windows branch, source replacement and continued readability of the open document. `tests/test_password_pdf.py:136` turns unexpected save errors into immediate test failures.
- Mapped the Windows progress failures to collected tests. `tests/test_bake_save.py:233` checks POSIX modes on POSIX because Python 3.14 exposes `fchmod` on Windows too. Fault injection, preserved bytes and cleanup assertions still run on Windows. `tests/test_file_size.py:9` and `tests/test_i18n.py:18` explicitly decode Python source as UTF-8. `tests/test_library_store.py:139` uses short case IDs so pytest can store the oversized fixture's test ID in `PYTEST_CURRENT_TEST` on Windows.
- The Linux-backend integration mark is the only added platform exclusion. No lint or type suppressions were added.

## Ran

- Before fixes, the screenshot test failed with the reported import error without `PYTHONPATH` (1 failed, 17 passed in the batch). A fresh venv reproduced the missing `setuptools.build_meta` wheel failure. Substituting the macOS service selection reproduced `share.error.unavailable`. A probe confirmed the open document used a file-backed stream. With `LC_ALL=C PYTHONUTF8=0`, both source-decoding checks failed. The original Intel cask URL returned HTTP 404.
- `env -u PYTHONPATH QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -v -ra --durations=10 -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true --junitxml=/tmp/task011-round3-junit.xml` passed with 529 passed and 10 skipped in 132.61 s. It included real LibreOffice conversion, all eight offscreen captures, Tests 9 and 10, ZIP preflight regressions and all five quality-gate checks. The skips were eight native OS or desktop cases and two Linux network-namespace capability checks.
- The focused regression batch passed all 45 cases. The final document/workflow batch passed 10 cases. The file-size and i18n checks passed all 3 cases with the ASCII locale. Ruff check, Ruff format check, mypy on 197 files and `git diff --check` passed.
- Ran the workflow's backend-install block in the fresh venv and built `pdf_signer-0.1.0-py3-none-any.whl` with `python -m pip wheel --no-deps --no-build-isolation --wheel-dir /tmp/task011-clean-wheel .`.
- Tested the actual Homebrew shell block with a stub for first success, retry success, retry failure and refresh failure followed by retry. The current Intel cask URL returned HTTP 200. A disposable stalled pytest test exited with code 1 and printed its ID and stack using the same watchdog settings with a one-second limit.

## Design conflicts settled

- The round 2 human decision supersedes the original workflow timing and install details in `docs/design/task-011.md:150` and `:162`. The workflow keeps the required Homebrew cask and retries only once after an attempted metadata refresh.

## Pending verification

- The orchestrator needs to push this round and verify the four GitHub jobs. Check the real Windows encrypted overwrite, Intel LibreOffice installation, and native desktop artifacts on Windows and both macOS runners. The Linux regression exercises the Windows code path but cannot establish native filesystem sharing semantics.
- The user's Linux live PDF, DOCX and shortcut check remains pending. Deferred Windows and macOS live checks remain in `docs/run-from-source.md`.

## Noticed, not touched

No additional out-of-scope defects identified.
