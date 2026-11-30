# Task 014, round 3

## Reviewed

- Read the task 014 design, the macOS share design in task 010, the Python guidelines, and both prior rounds’ handoffs. Reviewed the same-title test, its dispatch path, and the fixtures and file writes in all nine test files changed by this task.
- The existing Cocoa suppressions cover exceptions crossing the native dispatch boundary and PyObjC’s untyped NSURL return. The current Share UI test has no skip marker.

## Changed

- `tests/test_share_macos.py:264` removes double quotes from the fixture filename only on Windows, where the test’s file creation previously raised `OSError [Errno 22]`. Both routing cases still run on every platform. Linux and macOS still use the original name, and the Windows name retains Cyrillic, spaces, apostrophes, dollar-parentheses, backticks, and a semicolon.
- No additional Windows-incompatible file writes were found. The other quoted-name file writes are gated to native macOS tests. There are no new skips or suppressions.

## Verification

- A local probe of the test’s filename expression failed against `ntpath.isreserved` before the fix and passed afterward. The same probe confirmed the original quoted name for Linux and macOS.
- `python -m pytest -q tests/test_share_macos.py -k cannot_switch` passed both routing cases. The wheel built with `python -m pip wheel --no-deps --no-build-isolation`. The standalone `mypy pdf_signer tests` check passed.
- Three consecutive Linux runs of `python -m pytest -q -ra -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` each returned 679 passed and 17 skipped, including the Ruff and mypy gate and both CI stability regressions. Qt ran offscreen with LibreOffice required. The existing skips cover native desktop or other-OS tests and two network namespace probes. `git diff --check` passed.

## Open

- The orchestrator reruns GitHub CI. On Windows, check both routing cases, with and without rediscovery, and confirm that only the selected sharing service can receive the file.
- The Mac live check in `docs/run-from-source.md` remains deferred to the user.
