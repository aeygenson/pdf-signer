Round 2 review: the three fixes the human asked for are in the code.

- Share menu screenshot check: `tests/ci_screenshots.py:122` now requires at least 64 px, and the PNG checks still apply.
- Mail detection: `windows_mail.py:23` looks at the Simple MAPI `DLLPath` only. An extended-MAPI-only registration no longer enables Mail.
- Lossy ANSI path: `windows_mapi.py:80-93` adds `MAPI_FORCE_UNICODE` when the path does not round-trip through the ANSI code page. The existing error path covers a provider that cannot take it.
- I did not run the suite. The developer reports 656 passed and a clean gate. The orchestrator's CI run is still needed.
- Two harness flags are fine: the S606 suppression in `host_env.py` is for fixed URLs, and the platform guard in `windows_mapi.py` limits WinDLL to Windows.
- The developer chose the registry and flag behaviour the human decided in round 1, which differs from the approved design text. It is a documented, deliberate difference.
