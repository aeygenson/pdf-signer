# Developer round 2 — process runner and Word link-risk guard

## Read

- The round 2 user decision and earlier handoffs, including the round 1 security findings.
- The accepted Word guard, runner contract and ordered developer rounds in `docs/design/task-010.md`, plus the architecture, Python guidelines and deferred live checks.
- The existing runner, storage guards, platform tests and LibreOffice process tests.

## Changed

- Added the pure Word guard in `pdf_signer/core/office/word_guard.py`. It rejects unsupported formats, linked OLE, external relationships other than standard hyperlinks, fields, updateFields, and ambiguous, malformed or oversized packages. XML is parsed without loading external entities or extracting files. The scanner has no dependencies or log output.
- Added Windows job containment and system `taskkill.exe` fallback in `pdf_signer/core/share/process_windows.py`. Updated `runner.py` and `process_group.py` for bounded output capture, outcome preservation, Windows launch flags, and the opt-in relaxed exit-code check.
- Added crafted-package tests in `tests/test_word_guard.py`. Extended `tests/test_share_runner.py` with fake job and fallback tests, captured-output and launch tests, and real-process checks for cancel, timeout and wrapper exit.

## Design conflicts settled

- `docs/design/task-010.md` section C and the round 2 user decision name both potentially link-bearing fields and fields generally. The scanner follows the broader accepted wording and sends even a PAGE field to fallback. The PAGE test exercises this choice.
- The design requires bounded ZIP scanning without prescribing limits. The guard returns risk for more than 2,048 entries, 64 MiB compressed or declared total uncompressed content, or 8 MiB in one scanned XML part. It returns risk for unrecognized encodings and XML renamed to extensions outside the scanner's recognized set. The crafted tests cover these cases. Unrecognized XML encoding and ZIP extractor version tests first reproduced uncaught LookupError and NotImplementedError, then passed with the guard returning risk.
- `taskkill` runs only while the leader is still live. If assigning a Windows job failed and the leader already exited, PID-based fallback cannot safely establish ownership of descendants. With a job, closure still terminates its members after the leader exits. The native wrapper-exit test checks this behavior on whichever host runs the suite.

## Test and suppression audit

- The round 1 desktop marker skips interactive tests during offscreen runs. The LibreOffice marker can skip on developer machines and is strict when CI sets `PDF_SIGNER_REQUIRE_LIBREOFFICE=1`.
- The round 1 permission, symlink and FIFO exclusions target POSIX semantics or privileges missing on Windows. The macOS POSIX tests remain eligible. The separate native Windows junction acceptance test is still due in Step 8.
- The round 1 registry import suppression keeps `winreg` lazy on the Windows branch. This round adds no skips. Its suppressions are PY-SEC-2 on shell-free argument-list process calls and PY-DEF-3 on Expat's positional final-input flag.

## Verified on Linux

- `PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -rs` finished with 471 passed and 2 skipped in 114.20 seconds. The two skips require a native network namespace unavailable here. LibreOffice conversion ran. The suite passed Ruff and mypy for Linux, Windows and macOS platform views.
- `python -m pytest -q tests/test_word_guard.py` passed all 19 tests. The native Linux runner tests passed for cancel, timeout and wrapper exit in the full suite.
- `python -m ruff check pdf_signer tests`, `python -m ruff format --check pdf_signer tests` and `git diff --check` passed.
- `python -m pip wheel --disable-pip-version-check --no-cache-dir --no-deps --no-build-isolation --no-index --wheel-dir /tmp/pdf-signer-task010-round2 .` built the wheel.

## Still open

- Step 3 converter refactor comes next. Wire the scanner to the private source copy before both Word automation paths in Step 4 and test that a rejected document never launches a Word helper. The Windows/macOS converter, share, Qt integration and CI work remain in Steps 3–8.
- Test real Windows job containment, including wrapper exit, and real macOS process groups in CI. This Linux workspace only exercises the POSIX implementation and Windows substitutes. No Word/Pages automation, CI run or desktop screenshots were executed here.
- The Windows job behavior and `taskkill` syntax were checked against Microsoft's [job object documentation](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) and [taskkill reference](https://learn.microsoft.com/windows-server/administration/windows-commands/taskkill). Office registry keys, the Word Group Container and Telegram command flags were outside this round's changes and remain unverified on the installed apps.

## Noticed, not touched

- `docs/run-from-source.md:68` describes planned CI output in the present tense. Step 8 and the orchestrator's run will supply the corresponding evidence.
