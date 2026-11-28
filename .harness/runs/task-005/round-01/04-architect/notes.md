# Architect review, task-005 round 1: approved

Read: design, linux.py, linux_mail.py, linux_files.py, runner.py, service.py, share_actions.py, share_worker.py, the developer notes, the human notes, and the skip/noqa lines in the tests.

Not run: I have no Bash, so I did not run pytest, ruff or mypy. I rely on the developer's reported results (273 tests, ruff and mypy clean). The tester must re-run the gate.

- The design is implemented: the OS-neutral `ShareService`/`ShareBackend`, a Linux backend split into several modules, a worker off the UI thread, and a save-first flow where Cancel sends nothing.
- Mail: the Thunderbird/Icedove/Betterbird `-compose` path is the user's approved addition (human notes), so it is not an Ask-first violation. Other apps use `xdg-email`. Browser, webmail and missing handlers hide Mail and show the webmail hint.
- Weakened-check signs reviewed:
  - The 2 `skipif` markers are POSIX-only process-liveness tests, which is reasonable.
  - The `noqa` S603 and BLE001 lines carry PY-SEC-2 / PY-ERR-2 reasons and sit at the designed worker and runner boundaries.
- Small differences that do not change behaviour: the Mail target is hidden by `service.targets()`, and `show_in_folder` carries the hint as designed. The developer added `share.cancel` and a stale-path guard when sharing. Neither is an issue.

User's live check on KDE/Wayland:
1. Sign the CV and save it.
2. Open Share -> Mail. Thunderbird should open with the PDF attached and the file name as subject.
3. Share -> Telegram should show the chat chooser with the file.
4. Share -> WhatsApp (web) should open the site, select the file in Dolphin and put it on the clipboard.
5. Check Show in folder and Copy file (paste in Dolphin and in a browser upload box).
6. Check Send to phone if a phone is paired.
7. Set the default mail app to a browser: Mail should disappear and the webmail hint should appear.
8. Edit the PDF without saving, then press Share: Save as is offered first, and Cancel sends nothing.
