Tester round 3. Read windows_mail.py and tests/test_share_windows_installer.py and the run-from-source.md diff.
Ran: full suite on Linux (repo venv, QT_QPA_PLATFORM=offscreen): 661 passed, 15 skipped. Includes the code-quality gate (ruff, mypy).
Installer detection tests cover:
- the Windows Installer result, including the not-installed code
- a missing provider file
- the direct-lookup fallback
- the new Outlook case (no MAPI, so the web-mail hint shows)
The live-check doc covers classic Outlook (with the installer-registered variant), new Outlook and web-mail-only.
Not run: mutation checks in a temp copy (skipped). A real Windows MSI call is not testable on Linux, so it stays for the live check.
