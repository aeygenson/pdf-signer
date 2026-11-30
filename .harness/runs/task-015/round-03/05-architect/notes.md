# Final review, task-015 round 3 (architect)

Verdict: approved, next human (the design requires live checks only the user can do).

Checked: the workflows have no `secrets` binding (grep). The Sign step is inert, as design A1 says. The tests check `secrets.` and a `secrets:` key, exactly as the design lists.
I did not run the test suite or CI myself; I rely on the earlier steps' logs.

Security's medium finding (bracket form `secrets['X']` is not caught by the test) goes beyond the design's test list. The current workflows are clean. It is an optional hardening for a later task, not a design gap.

## User to check (Mac around 2026-12-07, Windows later)
1. Download the CI artifacts (the .dmg, the installer .exe, the window screenshots). Follow docs/install.md.
2. macOS: right-click -> Open (or Open Anyway) on first launch. Double-click a PDF in Finder. Check that "Open With" lists the app and that the default PDF app is not changed.
3. Windows: SmartScreen "More info -> Run anyway". Install without admin rights. Check the Start-menu entry. Check "Open with" for .pdf and that the default is not changed. Uninstall.
4. Check that the user data location is the same as in a run from source.
