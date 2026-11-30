# Tester notes, task-013 round 1

Read: design task-013, all new core/share/windows*.py, host_env, backends, helper and the three test files.
Ran: full suite on Linux (offscreen): 650 passed, 15 skipped (native platform skips). Also ruff check, ruff format --check and mypy pdf_signer tests: clean.
Weakened-check signs: the one S606 noqa in host_env.py has rule ID and reason (fixed URLs only); the skipped line in windows_mapi is just the non-Windows branch. Both fine.
Added: test_registry_name_with_separator_is_rejected_even_if_dll_resolves in tests/test_share_windows.py. The existing test passed even without the "\" / "/" guard, because the nested key was not in the fake registry.
Mutations (temporary copy, deleted): removed the webmail hint inversion, the telegram basename check and the MAPI user-abort mapping: all caught. Removed the "\" and "/" guard: not caught before, caught by the new test.
Not run: Windows-only tests (CI only); real Outlook/Thunderbird/Telegram/Explorer/clipboard paste: left to the live check.
