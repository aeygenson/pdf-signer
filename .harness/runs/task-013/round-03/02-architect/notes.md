Round 3 review: approved.

Read: windows_mail.py, tests/test_share_windows_installer.py, docs/run-from-source.md.

- MAPI detection now handles installer-registered providers (MSIComponentID via msi.dll with ctypes, no new dependency). The provider file must exist.
- DLLPath is the fallback; DLLPathEx is ignored. new Outlook gives the web-mail actions.
- Tests cover provide ok, provide failing, file missing, and locate fallback. Spaces and Cyrillic in the path are covered.
- The live-check doc covers classic Outlook and new Outlook.

I did not run the tests. CI is run by the orchestrator.
