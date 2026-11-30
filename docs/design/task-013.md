# Task 13 — Share on Windows (10a-3)

Source of truth: `docs/design/task-010.md` Step 5 and section D (approved, all decisions accepted), `docs/design.md` 3.9 and 8a.
This file only maps that design to files and tests. Where it is silent, task-010 decides.

## Goal

On Windows, the Share menu is built from a new `WindowsBackend`: Mail (Simple MAPI, only when a MAPI client is registered),
Telegram and WhatsApp desktop (when installed), WhatsApp/Evernote web, Show in folder and Copy file. Without a MAPI client there is
no Mail item; "Show in folder" and "Copy file" stay, with the web-mail hint. Linux behaviour is unchanged.

## Out of scope

- The Windows system Share dialog (decision Q5, deferred to the live check). `TargetId.SYSTEM_SHARE` is not added here.
- macOS share (task 14): no `macos*.py`, no PyObjC, no macOS branch in `open_url` (it returns FAILED outside Windows for now).
- `mailto:` in any form, as a fallback or otherwise. Evernote desktop. KDE Connect on Windows.
- Frozen/installed builds (10b): the helper uses `sys.executable -I -m pdf_signer...`, which works for source and venv installs.
- Changes to `ShareBackend`, `ShareService` behaviour, `ui/share_actions.py` menu code, `LinuxBackend`, `LinuxEnv`.

## Changes

| File | Change |
|---|---|
| `core/share/model.py` | add `TargetId.WHATSAPP = "whatsapp"` |
| `core/share/host_env.py` (new) | `HostEnv` dataclass (frozen, slots): `probe: Probe`, `run: HelperRunner`, `launch: HostLauncher`, `open_url: Callable[[str], bool]`, `python: str`. `system_host_env(probe=None)`: `system_probe()`, `runner.run`, `runner.launch`, `python=sys.executable`, `open_url` = `os.startfile(url)` on Windows (returns False on `OSError`), False elsewhere. `HostLauncher` is `launch` with keyword `ignore_exit_code`. |
| `core/share/backends.py` (new) | `default_backend(probe: Probe \| None = None) -> ShareBackend \| None`: Linux → `LinuxBackend()`, Windows → `WindowsBackend(system_host_env(probe))`, else `None`. Import `WindowsBackend` lazily is not needed (no OS-only imports at module level). |
| `core/share/service.py` | replace the `sys.platform.startswith("linux")` branch by `default_backend()`; drop the `sys` and `LinuxBackend` imports. |
| `core/share/windows.py` (new) | `WindowsBackend(env: HostEnv)`, same shape as `LinuxBackend`: `targets()` re-probes every call and caches mail exe/DLL, telegram exe, WhatsApp availability; `share()` dispatches; any other id or an item that is no longer available → `share.error.unavailable`; launch status other than STARTED → `share.error.failed`. Target order: mail, telegram, whatsapp, whatsapp_web, evernote_web, show_in_folder. `show_in_folder` carries `hint_key="share.hint.webmail"` iff mail is unavailable (the service copies it to Copy file). |
| `core/share/windows_mail.py` (new) | `mapi_client(probe) -> bool` and `launch_mail(env, path) -> LaunchStatus`. Detection: client name = `probe.registry("HKCU", r"Software\Clients\Mail", "")`, else the same under `HKLM`; empty → False. Name must not contain `\` or `/` (it is a registry key name; reject otherwise). DLL = `probe.registry("HKLM", rf"Software\Clients\Mail\{name}", "DLLPathEx")` else `"DLLPath"`; expand `%VAR%` with `probe.env` only; True iff `probe.is_file(Path(dll))`. Launch: `env.launch([env.python, "-I", "-m", "pdf_signer.core.share.windows_mapi", str(path)])` (default 2 s grace: alive = compose window open). |
| `core/share/windows_mapi.py` (new) | The helper. Module level (valid on any OS): ctypes `MapiFileDescW`, `MapiMessage` structures and constants (`MAPI_LOGON_UI=0x1`, `MAPI_DIALOG=0x8`, `SUCCESS_SUCCESS=0`, `MAPI_E_USER_ABORT=1`). `main(argv) -> int`: requires `len(argv) == 1` (or `["--probe"]`), the path absolute and `is_file`, else exit 2. Loads `ctypes.WinDLL(str(Path(SystemRoot)/"System32"/"mapi32.dll"))` (absolute, never by bare name); missing OS/DLL/export → exit 3. `--probe` only checks that `MAPISendMailW` is exported and exits 0, nothing is sent. Otherwise `MAPISendMailW(0, 0, byref(msg), MAPI_LOGON_UI \| MAPI_DIALOG, 0)` with `lpszSubject` = file name, no body, no recipients, one attachment (`lpszPathName` = path, `lpszFileName` = name), `nFileCount=1`. Result 0 or `MAPI_E_USER_ABORT` → exit 0; any other code → exit 1. The helper prints nothing and logs nothing (no path in any output). `if __name__ == "__main__": sys.exit(main(sys.argv[1:]))`. |
| `core/share/windows_apps.py` (new) | `telegram_exe(probe) -> Path \| None`: from `probe.registry("HKCU", r"Software\Classes\tg\shell\open\command", "")` take the leading double-quoted token (no quotes → ignore the value), else `%APPDATA%\Telegram Desktop\Telegram.exe` from `probe.env`; accept only when `Path.name.lower() == "telegram.exe"` and `probe.is_file`. `whatsapp_installed(probe) -> bool`: registry default value of `Software\Classes\whatsapp\shell\open\command` is non-empty in HKCU or HKLM (the `URL Protocol` value is an empty string, which `Probe.registry` reports as None, so the command key is the probe). Telegram launch: `[str(exe), "-sendpath", str(path)]`. |
| `core/share/windows_files.py` (new) | `explorer_exe(env) -> Path \| None`: `%SystemRoot%\explorer.exe` from `probe.env`, `is_file`. `show_in_folder(env, path) -> ShareResult`: `env.launch([str(explorer), "/select,", str(path)], ignore_exit_code=True)` (explorer returns 1 on success); not STARTED → `share.error.failed`. `web_target(env, path, url, hint_key)`: `open_url(url)` false → `share.error.failed`; reveal best-effort (failure only logged at debug); `ShareResult(ok=True, copy_file=True, notice_key=hint_key)`. WhatsApp app: same with `open_url("whatsapp:")`, hint `share.hint.whatsapp_app`. URL constants reuse `linux_files.WHATSAPP_URL`/`EVERNOTE_URL` (import, do not copy). `open_url` receives only these three fixed strings. |
| `strings/en.py`, `strings/ru.py` | add `share.whatsapp` ("WhatsApp" / "WhatsApp"), `share.hint.whatsapp_app` (en: "Paste the copied file into the WhatsApp chat before closing PDF Signer." / ru equivalent). No `share.error.mail_unsupported` (the item is hidden instead). |
| `tests/ci_screenshots.py`, `tests/test_ci_screenshots.py` | add the open Share menu to the screenshots (see Tests). |
| `docs/run-from-source.md` | live-check steps (see below); `docs/architecture.md` file table: new `core/share/` files. |

Each file stays at or under 300 lines. OS code stays in `core/share/` (`os.startfile` in `host_env.py`, `winreg` already in `core/platform.py`).
The Copy file clipboard code in `ui/share_actions.py` is not changed: `QMimeData.setUrls` with a `QUrl.fromLocalFile` makes Qt publish `CF_HDROP`
on Windows; the extra `x-special/gnome-copied-files` format is just a private format there.

## Interfaces and rules

- Every path reaches a process only as an element of an argv list (`shell=False`, already enforced in `runner.py`). No path is put into
  script text, a command string or a URL. `open_url` never receives user text.
- The helper is a separate process, so a hung or crashing MAPI client cannot hang or crash the app. The UI worker never waits longer than the 2 s grace.
- Exit/launch mapping: STARTED → `ShareResult(ok=True)`; FAILED or NOT_FOUND → `share.error.failed`. No retry, nothing half-done to clean.
- Logs: only `share target=… ok=…` (existing). No paths, registry values or argv in logs.
- Repeating a share has no state: each call re-probes and launches again.
- Source file is never written: the helper only reads the path by passing it to the MAPI client, which copies/reads the attachment.

## Behaviour on failure

| Case | Result |
|---|---|
| registry unreadable / value missing / DLL not a file | Mail hidden; show_in_folder carries the webmail hint |
| Telegram exe wrong basename or missing | Telegram hidden |
| helper exits non-zero within 2 s (no `mapi32`, export missing, client error) | `share.error.failed` |
| user cancels the compose window quickly | helper exit 0 → ok |
| `explorer.exe` missing / start error | `share.error.failed` |
| `os.startfile` raises `OSError` | `share.error.failed` |
| backend raises | caught by `ShareService.share` (existing) → `share.error.failed` |

## Tests

New `tests/test_share_windows.py` (fake `HostEnv`, runs on every OS), `tests/test_share_windows_mapi.py`, additions to service tests:

1. `default_backend`: Linux → `LinuxBackend`, Windows → `WindowsBackend`, macOS/other → `None`; `ShareService()` uses it; Linux tests unchanged.
2. Mail detection: HKCU name wins over HKLM; DLLPathEx before DLLPath; `%SystemRoot%` expansion; DLL missing; name with `\`; registry empty → Mail target unavailable and show_in_folder has `share.hint.webmail`; mail available → no hint.
3. Telegram: quoted command path; command without quotes ignored; `Telegram.exe` wrong basename (`evil.exe`, `Telegram.exe.bat`, `Telegram.exe` in a directory) rejected; fallback `%APPDATA%`; exact argv `[exe, "-sendpath", path]`.
4. WhatsApp app: shown only with the command key; `open_url` called with exactly `"whatsapp:"`; result `copy_file=True`, notice `share.hint.whatsapp_app`; web targets: exact URL, reveal argv, `copy_file`.
5. Exact argv of every `share()` with awkward paths: spaces, Cyrillic (`Договор №1.pdf`), `'`, `$(calc)`, backtick, `;`, `&`, `%PATH%`, a very long path, a path starting with `-` after `absolute()`. Assert the path is one list element equal to `str(path)` and appears in no other element. Show in folder: `[explorer, "/select,", str(path)]` with `ignore_exit_code=True`.
6. Failure mapping: launch FAILED/NOT_FOUND → `share.error.failed`; `open_url` False → same; unknown id or hidden item → `share.error.unavailable`; no `SYSTEM_SHARE` target exists.
7. Helper `windows_mapi` (pure parts on all OS): structure field layout and sizes are consistent with a table (compare with `ctypes.sizeof` pointers: `MapiMessage` has `ulReserved, lpszSubject, lpszNoteText, lpszMessageType, lpszDateReceived, lpszConversationID, flFlags, lpOriginator, nRecipCount, lpRecips, nFileCount, lpFiles`); `main` with a fake loaded DLL (injectable loader): the message passed has subject = name, one file with the exact path, flags `0x9`; return 0 and 1 map to exit 0 and 1; relative path, missing file, extra args → exit 2; DLL load failure → exit 3. The module imports on Linux without loading `mapi32`.
8. Strings: ru and en have the same key set; the new keys exist (existing parity test).

What GitHub's Windows runner can prove (tests marked `skipif(sys.platform != "win32")`):
- `python -I -m pdf_signer.core.share.windows_mapi --probe` exits 0 (`mapi32.dll` exists and exports `MAPISendMailW`; also proves `-I -m` finds the package).
- `system_probe().registry("HKLM", r"Software\Microsoft\Windows\CurrentVersion", "ProgramFilesDir")` is non-empty; a missing key → None (no raise).
- With no MAPI client on the runner (`HKLM\Software\Clients\Mail` missing or without a DLL), the real `WindowsBackend.targets()` has Mail unavailable and the hint set; the target list contains show_in_folder.
- `explorer.exe /select,` with a file in a path with spaces and Cyrillic starts (`LaunchStatus.STARTED`); `explorer_exe` resolves.
- `launch([sys.executable, "-c", "pass", path_with_odd_chars])` echo test: a child receives a path with spaces, Cyrillic, quotes, `$()`, backtick and `;` byte-exact in `sys.argv` (this proves argv quoting on the real `CreateProcess`).
- Copy file: call `Sharing._done` with a real saved file, then read the real clipboard with `ctypes` (`IsClipboardFormatAvailable(15)` = `CF_HDROP`, `DragQueryFileW`): the file list is exactly that path. If the runner session has no clipboard access, the test must fail with a clear message (do not skip silently on Windows).
- Screenshots: `tests/ci_screenshots.py` opens the Share menu through `window.editing.sharing.start()`, polls up to 10 s for a visible `QMenu` child of the window that has the "Copy file" action, saves `share-<theme>.png` with `grab()` (validated like `menu-*.png`) and closes it before the desktop capture. The menu content is asserted on Windows: contains "Show in folder" and "Copy file". `test_ci_screenshots.py` is adjusted to expect the new files (for offscreen too, so Linux covers the code path).

What GitHub's runner cannot prove, and stays for the deferred live check: a real compose window with the PDF attached in classic Outlook or Thunderbird (and that Thunderbird's MAPI
registration works), the new Outlook / webmail-only machine behaviour, Telegram's chat picker with `-sendpath`, WhatsApp desktop opened by `whatsapp:`, how Explorer
and chat apps accept the pasted `CF_HDROP`, and the Explorer selection result itself.

## Live check steps (written into `docs/run-from-source.md`)

Replace steps 6-8 by: (6) Mail with classic Outlook or Thunderbird as default: a new message with the PDF attached, subject = file name; close it. (6b) Machine without a
MAPI client (new Outlook, webmail only): no Mail item, a web-mail hint, Show in folder and Copy file work. (7) Show in folder with a path containing spaces and Cyrillic.
(7b) Copy file, paste into Explorer and a chat app: a real file arrives. (8) Telegram installed: chat picker with the file; Telegram not installed: no item. WhatsApp
desktop item opens the app and the file can be pasted; Evernote (web) opens the browser and the file can be pasted. Remove the sentence "also covers sharing features planned for later tasks" where it is now wrong.

## Risks

- `explorer.exe /select,` with a separate path argument: Python quotes it as `/select, "C:\a b\f.pdf"`. Explorer accepts this form; if the live check shows the wrong selection, change
  to a single `/select,"path"` element (the path still comes only from argv, never a shell). Residual risk, documented.
- `-I` ignores `PYTHONPATH`: a from-source run that only works through `PYTHONPATH` cannot start the helper (error `share.error.failed`). Run from source uses an installed (editable) package.
- MAPI clients may stay open after the helper returns; the helper is detached after the grace (like Linux mail). A user who edits or deletes the PDF in the split second
  before the client reads the attachment gets a stale or missing attachment: documented residual risk.
- Registry DLL detection says "registered", not "works"; a broken client gives `share.error.failed` (the design accepts this).
- `mapi32.dll` is loaded by absolute System32 path inside the helper only, never in the app process.
- Whiteout stays a visual cover, not redaction (user rule); sharing sends the saved file as is.

## Ask first

A new runtime dependency (ctypes only here); the system Share dialog (WinRT); changes to `ShareBackend`/`ShareService` public interface, `ui/share_actions.py` menu
code, CI workflow files; `mailto:` anywhere. The developer stops with `needs_human` for these.

## Steps (one developer round)

1. `model.py`, `host_env.py`, `backends.py`, `service.py` change; test 1; Linux suite unchanged and green.
2. `windows_apps.py`, `windows_files.py`, `windows_mail.py`, `windows.py`, strings; tests 2-6, 8.
3. `windows_mapi.py` helper; test 7 and the Windows-only `--probe` test.
4. Windows-only CI tests (explorer, argv echo, clipboard) and the Share menu screenshot; `tests/test_ci_screenshots.py`.
5. Docs: `run-from-source.md`, `architecture.md`, `design.md` 10a-3 marker only once the orchestrator confirms CI. Run ruff, mypy, full suite locally (gate clean); the Windows-only tests run only on CI, say so in the notes.
