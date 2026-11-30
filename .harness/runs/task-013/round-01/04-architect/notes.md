# Architect review, task-013 round 1

Verdict: approved.

What I read: docs/design/task-013.md, host_env.py, windows.py, windows_mail.py, windows_mapi.py, the test names in the three new test files, the share screenshot code, and the live-check steps in docs/run-from-source.md.

- `HostEnv`, `WindowsBackend`, the mail detection, the isolated MAPI helper and the argv forms match the design.
  - The helper loads `mapi32.dll` by its absolute System32 path, and `--probe` sends nothing.
  - The path stays one argv element and the Telegram launch uses `-sendpath`.
  - Target order and the webmail hint match.
- No `SYSTEM_SHARE`, no `mailto:`, no macOS code.
- Windows-only tests are marked `skipif` in `tests/test_share_windows_native.py`.
- The Share menu screenshot was added.
- The live-check steps for mail, no mail client, Telegram, Show in folder and Copy file were added to `docs/run-from-source.md`.
- `host_env.py:39` has `noqa: S606` with a reason: `open_url` only receives the fixed URLs. That is acceptable.
- `windows_mapi.py:63` uses `except OSError, AttributeError:` (the new Python 3.14 unparenthesised form), apparently with a comment. This is consistent with the project's use of the `type` statement.

Not run: I have no shell in this step, so I did not run the suite, ruff or mypy myself. The tester must confirm the 650 passing tests and the gate. The Windows-only tests run only on CI.
