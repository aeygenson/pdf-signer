# Security review, task 013 round 1

## Reviewed

- Compared the project diff against `3ed2dbd`, the commit before task 013. Read the approved design and decision, the Windows backend and native helper, the existing runner, saved-file checks, Qt clipboard path, tests, translations, and live checklist.
- Traced saved-file identity through the service to the Windows launchers and through the GUI callback to the clipboard. Explorer, Telegram and the isolated MAPI helper receive the path as one argument. No shell or interpolated script is used. The Windows share code does not write the source or evaluate document code. Whiteout remains a visual cover.
- The Windows registry and process environment identify system and installed applications. Explorer and the MAPI DLL use absolute paths. Telegram requires an absolute executable path and the expected basename, and ignores registry command arguments. Malformed MAPI client names with registry separators are rejected.
- Launch output is discarded and application logs omit attachment paths, registry values, arguments, contents and exception details. MAPI runs in a separate process with a bounded launch grace. The file list contains a path that consumers read later. Editing, moving or replacing the file before the receiving app reads it can change the outcome. This path-based behavior is an existing design limitation.
- The S606 suppression in `host_env.py:39` cites PY-SEC-2 and is justified by the three fixed URLs. The platform branch in `windows_mapi.py:56` guards access to the Windows-only DLL loader. It is production control flow, not a test skip. Native tests skip off Windows and the clipboard test fails explicitly if it cannot read the Windows clipboard.
- No dependency or lockfile changes. `pip-audit` was unavailable in the shell and the project environment.

## Findings

- Medium at `windows_mail.py:23` (PY-PRJ-2). An extended-MAPI-only registration can enable Mail when Simple MAPI is unavailable. The fake probe test encodes the same precedence. Detect the documented Simple MAPI provider registration and preserve the webmail fallback when it is absent. This mismatch is new and follows the task design. [Microsoft MAPI stub registry settings](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/windowsmapi/mapi32-dll-stub-registry-settings)
- Medium at `windows_mapi.py:87` (PY-SEC-2). A legacy provider can trigger ANSI conversion of the attachment path after it has been validated. A name that cannot round-trip can produce a missing attachment or potentially resolve to a different file. Reject lossy fallback and surface the existing share error. This is new, and actual wrong-file attachment was not reproduced on Windows. [MAPISendMailW](https://learn.microsoft.com/en-us/windows/win32/api/mapi/nc-mapi-mapisendmailw) · [Microsoft guidance on filename conversion](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-widechartomultibyte)

## Verification

- Ran `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra -p no:cacheprovider -o faulthandler_timeout=180` under Python 3.14 on Linux. **653 passed, 15 skipped** in 125.43 seconds. The skips covered native or real desktop tests and two network namespace checks.
- Built the wheel from a temporary archived checkout with `python -m pip wheel --no-deps --no-build-isolation --wheel-dir <temporary directory> .`. The build produced `pdf_signer-0.1.0-py3-none-any.whl`.
- Ran `ruff check --no-cache pdf_signer tests`, `ruff format --no-cache --check pdf_signer tests`, `mypy --cache-dir <temporary directory> pdf_signer tests`, and `git diff 3ed2dbd --check -- docs pdf_signer tests`. All exited successfully.

## Open

- GitHub CI remains with the orchestrator. This Linux review cannot verify native MAPI dispatch, Explorer selection, or clipboard delivery to Windows applications. The live checklist also covers mail compose, the client-free fallback, Telegram, and WhatsApp.
- Wrote the two inbox files only. No project edits or commits.
