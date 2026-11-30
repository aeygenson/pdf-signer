# Security review for task 013, round 3

## Reviewed

- Compared the complete project diff against pre-task commit `3ed2dbd`. Read the share design, both prior security handoffs, the user's round 3 decision, the Windows implementation and tests, and the existing platform probe, process runner, saved-file and clipboard code.
- The saved PDF reaches Explorer, Telegram and the isolated mail helper as one argument. The runner disables the shell and discards child output. Telegram validates the executable basename and discards registered command arguments. ShellExecute receives fixed URLs. Share logs omit file paths, registry values and arguments. The share code does not overwrite the source or run document macros or JavaScript. Whiteout remains a visual cover.
- The round 3 probe loads `msi.dll` by absolute System32 path, passes registry data as Unicode API parameters, uses `INSTALLMODE_NODETECTION`, and requires a resolved absolute file. Installer registration takes precedence over direct DLL paths, and a failed lookup preserves the web-mail fallback. The resolved provider path is used for discovery. Compose runs through the system MAPI stub in the isolated helper, with a dialog, no recipients and one attachment. The Unicode flag protects against lossy ANSI path conversion. [Installer lookup modes](https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msiprovidequalifiedcomponentw) · [MAPI registry precedence](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/windowsmapi/mapi32-dll-stub-registry-settings)
- The S606 suppression at `pdf_signer/core/share/host_env.py:39` is justified by the fixed URL call sites (PY-SEC-2). The platform guard at `pdf_signer/core/share/windows_mapi.py:58` guards a Windows-only loader. Native test skips are platform-specific, and the Windows clipboard test fails if it cannot read the file list. No dependency, lockfile, workflow, or runtime package changes were present. `pip-audit` was unavailable in the shell and project environment.
- No blocking security findings. Saved-file identity is rechecked before dispatch and clipboard publication. A receiving app may read the same path later, so replacing the file after validation remains the documented residual risk.

## Verification

- `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra -p no:cacheprovider -o faulthandler_timeout=180` passed 661 tests with 15 skips in 137.50 seconds, including the quality gate and screenshot tests. Skips covered native platform and desktop tests and two Linux network namespace checks.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra -p no:cacheprovider tests/test_share_windows*.py` passed 36 tests with five native Windows skips.
- `ruff check --no-cache pdf_signer tests`, `ruff format --no-cache --check pdf_signer tests`, `mypy --cache-dir <temporary directory> pdf_signer tests`, and `git diff 3ed2dbd HEAD --check -- docs pdf_signer tests` passed.
- `python -m pip wheel --no-deps --no-build-isolation --wheel-dir <temporary directory> .` built `pdf_signer-0.1.0-py3-none-any.whl` from an archived checkout.

## Open

- Round 3 GitHub CI remains with the orchestrator. The installer tests mock the native calls, so actual provider resolution and compose on classic Outlook or Thunderbird remain for the live Windows check. The checklist also covers new Outlook, web-mail fallback, Telegram and WhatsApp, Explorer selection, and clipboard paste into Explorer and chat apps.
- Wrote the two inbox artifacts only. No project files were edited or committed.
