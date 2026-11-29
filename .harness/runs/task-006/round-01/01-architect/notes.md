Design: `docs/design/task-006.md`. Also edited the Windows/macOS paragraph in `docs/design/task-005.md`.

- Main decision: extract the WhatsApp-web steps into `web_target(env, path, url, hint_key, name)` in `linux_files.py`. WhatsApp and Evernote are thin callers. Add `TargetId.EVERNOTE_WEB`, two strings (ru and en), and a `targets()`/`share()` branch in `linux.py`.
- URL: fixed `https://www.evernote.com/client/web`. I could not check it, because I have no network access here. Your live check confirms it, and it is a single constant if it needs to change.
- No UI, service or clipboard changes. Only code under `pdf_signer/core/share`, the strings and the tests change. Nothing was run, because this is a design step.
