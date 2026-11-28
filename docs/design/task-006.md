# task-006: Share -> "Evernote (web)"

## Goal
The Share menu gets "Evernote (web)" / "Evernote (веб)" next to "WhatsApp (web)". It works the
same way: open the Evernote web app in the default browser, reveal the saved PDF in the file
manager, put the file on the clipboard, show a hint to drag or paste it into a note.
Builds on `docs/design/task-005.md`; nothing there is restructured.

## Out of scope
Evernote desktop app, email-to-Evernote, Evernote API, any network access from the app,
Windows/macOS implementation (only a note in task-005.md, already added), new dependency,
changes to the UI/clipboard code, changes to WhatsApp web behaviour.

## Changes
- `pdf_signer/core/share/model.py`: add `TargetId.EVERNOTE_WEB = "evernote_web"`.
- `pdf_signer/core/share/linux_files.py`: replace the body of `whatsapp_web` by a shared
  helper and make both targets thin callers:
  ```python
  def web_target(env, path, url, hint_key, name) -> ShareResult
  def whatsapp_web(env, path) -> ShareResult   # web_target(..., WHATSAPP_URL, "share.hint.whatsapp", "WhatsApp Web")
  def evernote_web(env, path) -> ShareResult   # web_target(..., EVERNOTE_URL, "share.hint.evernote", "Evernote Web")
  ```
  `web_target` is exactly the current WhatsApp code: `env.launch(["xdg-open", url])`; not
  `STARTED` -> `ShareResult(False, error_key="share.error.failed")`; then `show_in_folder`,
  its failure only logged at debug (`"Could not reveal file for %s"`, name); return
  `ShareResult(True, copy_file=True, notice_key=hint_key)`. Module constants
  `WHATSAPP_URL = "https://web.whatsapp.com/"`, `EVERNOTE_URL = "https://www.evernote.com/client/web"`
  (fixed https; no user data, no query). The URL is Evernote's web client entry; an
  unauthenticated user is redirected to its sign-in page by Evernote, which is fine.
  The architect has no network access: the user's live check confirms it opens.
  Update the module docstring ("web targets").
  If the file would pass 300 lines, split; it is ~60 lines now.
- `pdf_signer/core/share/linux.py`: in `targets()` add, right after WhatsApp web,
  `ShareTarget(TargetId.EVERNOTE_WEB, "share.evernote_web", available=bool(env.which("xdg-open")), hint_key="share.hint.evernote")`;
  in `share()` add `if target_id == TargetId.EVERNOTE_WEB: return evernote_web(env, path)`
  next to the WhatsApp branch. (Order of the existing targets unchanged.)
- `pdf_signer/strings/en.py`, `ru.py` (same keys in both; `tests/test_i18n.py` is the gate):
  - `share.evernote_web`: "Evernote (web)" / "Evernote (веб)"
  - `share.hint.evernote`: "Drag the PDF from its folder or paste the copied file into a note in Evernote before closing PDF Signer." /
    "Перетащите PDF из папки или вставьте скопированный файл в заметку Evernote, пока PDF Signer открыт."
- `docs/design.md` 3.9 / item 6: no change needed (already lists the target).

## Interfaces
`web_target(env: LinuxEnv, path: Path, url: str, hint_key: str, name: str) -> ShareResult`;
`evernote_web(env: LinuxEnv, path: Path) -> ShareResult`; `TargetId.EVERNOTE_WEB`; two string
keys above. Errors: only `share.error.failed` (xdg-open failed to start/exited non-zero).
The file path is never in the URL; as a single argv element it only reaches
`show_in_folder` (gdbus URI or `xdg-open <parent dir>`), exactly as for WhatsApp.
Existing save-first flow, identity check, `copy_file` clipboard and logging in the UI/service
are reused unchanged (the target is dispatched by `target_id` like the others).

## Behaviour on failure
- xdg-open missing at menu time: not listed. Removed before click: `launch` fails ->
  `share.error.failed`, nothing copied (no `copy_file`).
- Reveal fails: ignored (debug log), file still copied, hint shown.
- Running twice just opens another browser tab/reveals again; no state kept.

## Tests (`tests/test_share_linux.py`, fake env as there)
- Listed with `xdg-open`, not listed without it; hint_key `share.hint.evernote`; sits after
  WhatsApp web in the list.
- `share("evernote_web", path, None)`: first launch argv is exactly
  `["xdg-open", "https://www.evernote.com/client/web"]`; the reveal step gets the path as one
  element/URI for paths with spaces, Cyrillic and quotes (`'`); result `ok`, `copy_file` True,
  `notice_key == "share.hint.evernote"`.
- xdg-open launch failure -> `share.error.failed`, `copy_file` False, no reveal call.
- Reveal failure still returns ok with `copy_file`.
- WhatsApp web tests unchanged and passing; i18n parity test passes; ruff/mypy gate clean.
- User's live check (KDE/Wayland): Share -> Evernote (web) opens Evernote in the browser, the
  file is selected in Dolphin and can be pasted or dropped into a note.

## Risks
- The Evernote web URL may change; it is one constant. Clipboard on Wayland: as in task-005.
- Refactor must not change WhatsApp behaviour (argv, debug log text may now name the target).

## Ask first
New dependency; any network code in the app; changes to `ShareBackend`/`ShareResult`/UI.

## Steps
1. Add `TargetId`, strings, the `web_target` refactor + `evernote_web`, the two lines in
   `linux.py`, and the tests; run the gate and the full test suite. (One round.)
