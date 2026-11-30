# task-013 architect notes (design)

Design: `docs/design/task-013.md` (also edited `docs/run-from-source.md` live-check steps 6-8).

- Maps task-010 Step 5 to files: `host_env.py`, `backends.py` (selection, replaces the Linux-only branch in `service.py`), `windows.py`, `windows_mail.py` (registry MAPI detection), `windows_mapi.py` (ctypes helper process, no new dependency), `windows_apps.py`, `windows_files.py`, `TargetId.WHATSAPP`, strings ru/en. Menu UI and Linux untouched.
- Every path goes only as an argv element; the helper has an injectable DLL loader and a `--probe` mode so Windows CI can prove `mapi32` + `-I -m` start without sending mail. Windows CI also proves explorer start, argv byte-exactness, `CF_HDROP` on the real clipboard, and the open Share menu screenshot.
- Not provable on CI (listed for the live check): real compose in Outlook/Thunderbird, Telegram picker, WhatsApp app, paste behaviour in Explorer/chat apps. macOS `open_url` and the system Share dialog are left out.

Known deviations from task-010 text (small): WhatsApp app is detected through the `shell\open\command` default value (the `URL Protocol` value is empty and `Probe.registry` drops empty values); `open_url` has no macOS branch until task 14.

Not run: nothing (docs only).
