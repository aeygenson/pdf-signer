# Task 012 developer round 2

## Read

Read the task 010 Step 4 and accepted Office decisions, task 012 design, architecture conventions, Python guidelines, prior handoffs, and the actual macOS converters, cleanup scripts and tests.

## Changed

- `pdf_signer/core/office/mac_cleanup.py` uses bare `quit` for Word. The previous app-wide quit suppressed the save prompt. Both Pages paths already used bare `quit`. The existing launch-state and document-count guards still apply, and Word retains its shared file lock across probe, conversion and cleanup.
- `tests/test_office_mac_cleanup.py` checks that every app quit in the Word and Pages conversion and cleanup scripts uses the default save behavior. The approved no-save closes apply to private conversion documents. The existing contention test uses POSIX flock, so its Windows skip is appropriate. It ran on Linux. No skip or suppression was added in this step.
- `docs/design/task-012.md` and `docs/run-from-source.md` record the accepted risk that cleanup addressed by app name can reach an instance relaunched during conversion. The deferred live check now covers the save prompt.

## Ran

- `python -m pytest -q tests/test_office_mac_cleanup.py -k default_save_prompt` first failed on the Word cleanup script (1 failed, 3 passed). After the fix all 4 cases passed.
- `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` finished with 619 passed and 10 skipped. Real LibreOffice conversion and the quality gate, including all three mypy platform targets, passed. Two skips were for unavailable network namespace support, and eight require another OS or an enabled desktop run.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy pdf_signer tests`, `git diff --check` and `python -m pip wheel --no-build-isolation --no-deps --wheel-dir /tmp/pdf-task012-decision-wheel .` passed.

## Pending verification

The orchestrator runs GitHub CI. Live Word and Pages checks require the deferred Windows and macOS machines. Review the three app quit sites and the macOS checklist for the approved save-prompt behavior.

## Noticed, not touched

None.
