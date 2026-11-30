# Security review, task 013 round 2

## Reviewed

- Compared the complete project change with `3ed2dbd`. Read the share design, Python rules, Windows backend and tests, screenshots, existing process runner, registry probe, saved-file checks and Qt clipboard callback. Read the prior security handoff and the user's round 2 decisions.
- The Windows backend uses an absolute executable path and an argument list for each PDF launch. Telegram discards registry command arguments. ShellExecute receives only the fixed web and WhatsApp URLs. The helper loads the system MAPI DLL by absolute path and requests a compose dialog with no recipients. The share path has no source writes or document-code execution. Whiteout remains a visual cover.
- Saved-file identity is rechecked before dispatch and before publishing the clipboard file URL. A receiving app reads the file later, so a file replaced after the final check can still change the result. This is the accepted residual risk of path-based handoff. Launch output is discarded and the Windows share code logs outcomes without document paths or registry data. No secrets or dependency, lockfile, or workflow changes appeared in the project diff. The shell and project environment had no `pip-audit`.
- The `host_env.py:39` S606 suppression is narrow and justified by the three fixed URLs (PY-SEC-2). The branch in `windows_mapi.py:58` guards the Windows-only DLL loader. Native tests skip on other OSes and the native clipboard test fails if the file list cannot be read.
- Round 2 covers the compact screenshot, the fallback for extended-MAPI-only registrations, and lossless legacy-provider handling. For paths that cannot round-trip through the Windows ANSI code page, the helper sets the documented Unicode requirement. [Microsoft MAPISendMailW reference](https://learn.microsoft.com/en-us/windows/win32/api/mapi/nc-mapi-mapisendmailw)

## Finding

- Medium at `pdf_signer/core/share/windows_mail.py:23` (PY-PRJ-2). An installer-registered Simple MAPI provider can be missed. The probe returns false when `DLLPath` is absent or names no file directly, even when Windows can resolve a working provider through `MSIComponentID`. A fake registry with only that component value reproduced the hidden Mail result on Linux. This is a compatibility gap from the task's original path-only detection and affects users with such a registration. It gives no attacker a new capability. Verify with the user's actual classic Outlook registration during the deferred live check. A detection fix should validate the resolved Simple MAPI provider before offering Mail. [Microsoft MAPI stub registry settings](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/windowsmapi/mapi32-dll-stub-registry-settings)

## Verification

- Ran `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra -p no:cacheprovider -o faulthandler_timeout=180` in a temporary archived checkout using the project's Python 3.14 environment. **656 passed, 15 skipped** in 136.76 seconds, including the quality gate and screenshot tests. Skips cover Windows/macOS, live desktop, and two Linux network namespace checks.
- Ran `ruff check --no-cache pdf_signer tests`, `ruff format --no-cache --check pdf_signer tests`, `mypy --cache-dir <temporary directory> pdf_signer tests` and `git diff 3ed2dbd --check -- docs pdf_signer tests`. All passed.
- Ran `python -m pip wheel --no-deps --no-build-isolation --wheel-dir <temporary directory> .` in the archived checkout. It built `pdf_signer-0.1.0-py3-none-any.whl`.

## Open

- Round 2 GitHub CI remains with the orchestrator. Native compose and cancellation, mail-client fallback, Telegram and WhatsApp behavior, Explorer selection, and clipboard pasting remain for the Windows live check in `docs/run-from-source.md`.
- Wrote the two inbox files only. No project edits or commits.
