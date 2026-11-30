# Architect review, task-014 round 1

Verdict: approved, next the tester.

I read the code and compared it with docs/design/task-014.md. I did not run the suite, because the architect role has no shell. The developer's "three suites green" claim is unverified by me, so the tester should run it.

What matches the design:
- macos.py: target list, Mail only for `None` or `com.apple.mail`, a share sheet with choices, Telegram and WhatsApp detection, web targets including Yahoo, and the web-mail hint on Show in folder. Paths are never put in script text.
- PyObjC is pinned to 13.1 with the darwin marker in pyproject.toml and is listed in THIRD_PARTY.md.
- macos_bridge.py has 3 `noqa` lines, each with a reason, at the native boundary. That is acceptable.
- The flaky convert test now catches `FileNotFoundError` and `ProcessLookupError`, and a regression test for it was added.
- test_share_ui.py now waits up to 30 s with the heartbeat assertion kept.
- The CI script tries the cask twice, then the official DMG for the cask version, the previous version and the newest version. It checks the SHA-256 and fails with `::error::` if nothing verified installs.
- ci_screenshots.py captures the Share menu on cocoa.
- run-from-source.md has the Mac live-check steps.

For the tester:
- Run the full suite three times on Linux and run the gate.
- Check that the `[exit]` convert test no longer flakes.
- Check that the macOS native tests are skipped on non-darwin.
- Confirm the Yahoo tests exist for Linux and Windows.

For the user (deferred, Mac around 2026-12-07): the live check in docs/run-from-source.md. It covers Apple Mail with the attachment, the share sheet, Show in folder, Copy file and Yahoo web.
