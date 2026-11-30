# task-014 final review (architect)

Verdict: approved, next human (the Mac live check is deferred to the user).

What I read: the design, the security handoff, `macos_bridge.py`, and `service.py`'s dispatch. I did not re-run the suite. I rely on the tester's log (677 passed, 3 runs, gate clean).

Security's medium finding (`macos_bridge.py:154`): service ids are titles, and `service.py:93` refreshes the list just before dispatch. This matches the approved design (line 48: id = title, repeated title gets " (2)"). Choosing a wrong service needs two installed share services with the same title, listed in a different order between the menu and the click. The user cannot tell those two apart in the menu anyway. I treat it as a documented residual risk. It is not a design change and not a reason to reject. If you want it closed later, bind the id to the service's real identity.

Harness flags: the skipped test in `tests/test_share_ui.py` and the `noqa` lines in `macos_bridge.py` (PY-ERR-2) are the documented native-boundary exceptions. This is acceptable.

## For you, on the Mac (about 2026-12-07)
Follow the steps in `docs/run-from-source.md`:
1. Apple Mail: Share > Mail opens a compose window with the PDF attached and the subject set to the file name.
2. Share sheet: AirDrop, Messages, and Telegram/WhatsApp if installed.
3. Show in folder reveals the file in Finder.
4. Copy file: paste into Finder or a mail draft and check the file arrives.
5. Yahoo Mail (web): the browser opens mail.yahoo.com, the file is on the clipboard and shown in its folder, and the hint is displayed.

Also check the CI screenshots for the open Share menu on macos-arm.
