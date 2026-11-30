# Task 012 developer round 3

## Read

Reviewed the approved Word/Pages design, architecture and Python guidelines, prior handoffs, and the actual runner, converters and fallback tests. The round 2 macOS test skip is for POSIX file locking on Windows. The test runs on Linux.

## Changed

- The shared tree runner identifies specific Windows process-creation denials. The Word backend classifies those and recognized native denial exit codes with empty stdout as unavailable, so the existing chain tries LibreOffice.
- The constant PowerShell script emits a startup marker before COM automation. A marker followed by a native denial code, an unexplained nonzero exit, or an explicit document failure still ends conversion with the document error. Cancel and timeout remain terminal.
- Updated the Windows exception in the task design and added regression tests at the process boundary that exercise the Word and LibreOffice converter objects through `convert_to_pdf`. Review the recognized Windows codes and the startup marker preceding COM. No test or gate was weakened.
- Native exit codes follow [Microsoft's NTSTATUS reference](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-erref/596a1078-e883-4972-9bbc-49e60bebca55).

## Ran

- Before the fix, `python -m pytest -q tests/test_office_boundary.py -k startup_denial` reproduced both fallback failures (2 failed, 3 passed). After the fix, all five cases passed.
- `python -m pytest -q tests/test_office_boundary.py tests/test_office_scripts.py tests/test_convert_chain.py` passed all 61 tests.
- With `PDF_SIGNER_REQUIRE_LIBREOFFICE=1`, `python -m pytest -q tests/test_convert_libreoffice.py tests/test_real_libreoffice.py` reported 20 passed and 1 skipped, including live Linux DOCX conversion.
- `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` reported 624 passed and 10 skipped. The quality gate passed, including mypy for Linux, Windows and macOS. Two skips were for network namespace support, seven require another OS, and one is an opt-in desktop check.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `git diff --check`, and `python -m pip wheel --no-build-isolation --no-deps --wheel-dir /tmp/pdf-task012-round3-wheel .` passed.

## Pending verification

The orchestrator runs GitHub CI. The live Windows and macOS Word and Pages checks remain deferred as documented in `docs/run-from-source.md`. The denial cases in the Linux tests simulate Windows process results.

## Noticed, not touched

None.
