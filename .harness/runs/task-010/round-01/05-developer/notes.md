# Developer round 1 — platform base

## Read

- The accepted human handoff, the per-round Steps and sections A and F in `docs/design/task-010.md`, the referenced sections in `docs/design.md`, the architecture rule, the Python guidelines and the deferred live checks.
- The existing path, storage, process-runner and converter code and the tests affected by native paths or POSIX APIs.

## Changed

- Added `core/platform.py` with host detection, injectable probes, read-only Windows registry lookup and ordered LibreOffice candidate paths.
- Updated `paths.py` with Windows roaming and macOS Application Support paths. Linux still resolves XDG paths at call time.
- Updated the storage and POSIX process guards for Windows typing. Kept the existing Windows reparse-point checks and POSIX permission checks.
- Isolated test home environments, registered the desktop marker and added platform and LibreOffice guards. The quality test now runs mypy for Linux, Windows and macOS on each host.
- Added tests for all path branches, candidate order and the settings/library round-trip through the actual host paths. The portable library fixture now creates the resolved parent directory before tests create their own entries.

## Design conflicts settled

- `docs/design/task-010.md:98` names a paired directory lookup, while lines 102 and 106 preserve existing Linux lookup behaviour. The private helper resolves a single directory per call, so a valid absolute XDG config path still works when the home lookup fails. A regression test exercises that case.
- `docs/design/task-010.md:91` describes installed LibreOffice paths. Relative values from the Windows registry or Program Files variables are ignored so an invalid installation path cannot select an executable relative to the working directory. The candidate test covers this.

## Verified on Linux

- Before the changes, `python -m mypy --platform win32 pdf_signer tests` reported 23 errors across six files because it saw POSIX-only APIs in the Windows view. The three mypy targets now pass in the quality test.
- The first full run had 435 passed, 4 failed and 2 skipped. The four storage tests assumed the parent folder existed after isolation moved the library to its default nested directory. After fixing the fixture, `python -m pytest -q tests/test_library_store.py tests/test_platform_paths.py` passed all 26 tests.
- Final `PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -rs`: 440 passed, 2 skipped in 95.10 seconds. Both skips require a native network namespace, which failed its probe locally. Linux LibreOffice conversion ran.
- `python -m ruff check pdf_signer tests`, `python -m ruff format --check pdf_signer tests` and `git diff --check` passed. The format check covered 171 files.
- `python -m pip wheel --disable-pip-version-check --no-cache-dir --no-deps --no-build-isolation --no-index --wheel-dir /tmp/pdf-signer-task010-wheel .` built the wheel successfully.

## Open for later rounds

- Review the path fallbacks and Windows registry view handling. Registry lookup and storage on Windows, and storage on macOS, still need evidence on those systems. The LibreOffice registry key is taken from the design and has not been verified against an actual Windows installation.
- This round covers Step 1 of the eight developer rounds. Process-tree support, converter and share integration, file-open events, shortcuts, CI and screenshots belong to Steps 2–8. No Windows or macOS CI ran here.

## Noticed, not touched

- `docs/run-from-source.md:68` describes the planned CI evidence in the present tense. This round only provides the Linux results above.
