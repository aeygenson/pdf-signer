# Task 011 round 5 developer

## Read

- Read the round 4 human decision, earlier handoffs, the approved task designs, the architecture and the Python guidelines. The prior run reported 14 Windows failures in the two share test modules. Linux and macOS ARM passed in that run. The user reserved macOS Intel for a separate decision.
- Inspected the clipboard writer in `pdf_signer/ui/share_actions.py:203`, the two affected test assertions and the existing Linux-only mark in `tests/test_share_e2e.py`. Also checked the existing workflow, ZIP preflight call and suspended-launch runner docstring.

## Changed

- `tests/test_share_linux.py:13` skips the Linux desktop backend module on other systems. The Windows failures came from trying to create filenames with literal double quotes. Those filenames and all test assertions still run on Linux. The fixture setup uses a local `LinuxEnv` variable so the file stays at the 300-line limit (PY-PRJ-1).
- `tests/test_share_ui.py:114` and `tests/test_share_ui.py:155` compare clipboard-decoded paths with the expected `Path`. The application passes a native path to `QUrl.fromLocalFile` and puts the resulting file URL on the clipboard. The forward slashes appear when Qt decodes the URL with `toLocalFile()` in the tests. The assertions still require exactly one URL for the expected file and retain the existing MIME checks. Product code is unchanged.
- No new lint or type suppressions. The module-level skip is limited to the Linux backend tests.

## Ran

- The prior native Windows failures provided the red baseline. A local probe confirmed that Windows path rules reject the quoted fixture name, and that the two path spellings differ as strings but identify the same Windows path. A module load probe confirmed the marker selects Windows for skipping and allows Linux.
- `python -m pytest -q tests/test_file_size.py tests/test_share_linux.py tests/test_share_ui.py`: 30 passed. The first full run exposed the size violation in the initial patch. The size test passed after compacting the fixture setup.
- `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true`: 531 passed and 10 skipped in 130.94 seconds. Eight skips require a native OS or desktop session, and two require Linux network namespace support.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy pdf_signer tests`, and `git diff --check`: passed. `python -m pip wheel --no-deps --no-build-isolation --wheel-dir /tmp/task011-round5-wheel .`: wheel built.

## Pending verification

- The orchestrator owns the GitHub rerun. Check the Windows full-suite result, then the native desktop tests and screenshots. Native Windows and macOS checks did not run locally. The user's Linux live check also remains pending.

## Design conflicts settled

None.

## Noticed, not touched

- `.github/workflows/ci.yml:35`: the previous Intel macOS run failed on the PyMuPDF source build and LibreOffice cask download, per the human handoff. The runner configuration is intact pending the user's Intel support decision.
