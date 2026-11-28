# task-005 design (architect, round 1)

Design: `docs/design/task-005.md`

Main decisions:
1. OS-neutral `core/share/` package (Qt-free): `ShareTarget(id, label_key, available, hint_key, choices)`, `ShareResult`, `ShareBackend` Protocol, `ShareService` (3 s cache, availability re-checked on `share()`). The menu is built only from `targets()`. Only `LinuxBackend` is built. Task 8 adds Windows and macOS backends behind the same Protocol (paragraph in the design).
2. All processes go through `runner.py`: `run()` for short helpers (killed on timeout) and `launch()` for GUI programs (detached, 2 s grace, never killed, reaper thread). The UI calls them only from a `QThreadPool` worker, so it never hangs. Mail uses `xdg-mime` to find the default handler, reads its `.desktop` file to tell a browser from a mail app, then runs `xdg-email --attach`. Browser or no handler: Mail is hidden and Show/Copy get the "attach in web mail" hint. Telegram, flatpak, snap and KDE Connect are detected without guessing. Clipboard goes through Qt (`text/uri-list` plus the gnome format).
3. UI is one `Share` action (toolbar and File menu). Save-first dialog (Save / Save as / Cancel), then async discovery, then a popup menu.

Things for you to know:
- I chose a package `core/share/`, not `core/platform.py` (the `platform` name shadows stdlib, ruff A005). I edited `docs/design.md` 3.9, `docs/architecture.md` 11 and PY-PRJ-2 to allow Linux code in `core/share/`.
- Risks to check in the live run: `xdg-email --attach` behaviour on KDE, the snap and flatpak Telegram forms (I could not test them), and the Wayland clipboard, which only lasts while the app runs.
- No new dependency and no questions blocking the design. Nothing was run: this step only writes docs.
