Round 3 tester: the only change since round 2 is tests/test_share_macos.py:264. On Windows the fixture filename now drops the double quote, which Windows forbids. Linux and macOS keep the full ugly name.
Ran the full suite three times on Linux with the project venv and QT offscreen: 679 passed, 17 skipped each time, including the code-quality gate. The flaky convert test did not fail in any run.
Not run: Windows and macOS CI. They need the orchestrator's push.
