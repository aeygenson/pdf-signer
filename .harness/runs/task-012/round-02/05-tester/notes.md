# Tester, task-012 round 2

Read: round 2 developer notes, mac_cleanup.py quit sites, the new default-save-prompt test, the skip in tests/test_office_mac_cleanup.py.
Ran: full suite with the main checkout's venv (QT_QPA_PLATFORM=offscreen): 619 passed, 10 skipped (same as the developer reported).
The one flagged skip is skipif(win32) for a POSIX-flock test: platform-only, fine.
The bare `quit` test is line-based (weak but matches the three real sites: mac_cleanup.py:56,78, pages_macos.py:35).
Not done: mutation checks in a temp copy, no Windows/macOS/Word/Pages runs (none available); CI is the orchestrator's.
Open: the accepted risk about name-addressed cleanup reaching a relaunched app is documented in the design.
