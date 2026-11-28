# Architect review, task-001 round 2

**Verdict: approved.** I read the design (docs/design/task-001.md), install.sh and uninstall.sh.

- Every Python call in install.sh now uses `-I`. This covers the venv creation, the venv's pip, the desktop-file generator and the launcher.
- The launcher is written after the install, with the desktop file. A failed install therefore leaves no launcher pointing at a missing venv, as the design requires.
- uninstall.sh asks before deleting the library or the settings. With no tty it keeps both.
- Running the install twice gives the same result, because the venv, the files and the launcher are simply rewritten.

I had no shell in this step, so I ran no tests and did not re-run the temp-HOME install. I did not re-check the earlier viewer code in this round. I rely on the tester's round 2 result (29 tests passed, install verified) and on security's check in this round.
