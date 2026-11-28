# task-005: Share (mail, Telegram, WhatsApp web, phone, show/copy file)

Sources: design.md 3.9, 5, 8a, 10 item 5; architecture.md 11; python-guidelines.md.

## Goal
After saving a signed PDF the user clicks **Share** (toolbar, or File menu) and picks
Mail, Telegram, WhatsApp (web), Send to phone, Show in folder or Copy file. The menu lists
only what works on this computer right now. Mail always uses the system's default mail
program. The UI knows nothing about Linux programs: it renders a list of share targets
that an OS backend supplies, so Windows and macOS backends (task 8) add no UI change.

## Out of scope
- Windows and macOS backends (task 8). Only the interface and a Linux backend now.
- Any network access from the app (WhatsApp web is opened by the browser, not by us).
- A `mailto:` fallback (cannot attach), a hard-coded Thunderbird path, KDE Connect pairing,
  Telegram/WhatsApp login, sending without the user's final click in the target program.
- Sharing unsaved state, sharing several files, changing how Save works.
- New runtime dependencies (none needed: `subprocess`, `shutil`, `configparser`, Qt).

## Changes

### Where the code lives: `pdf_signer/core/share/` (new package, Qt-free)
We use a package, not `core/platform.py`: Python's `platform` name is a stdlib module
(ruff A005) and the code is several small files. `core/platform.py` stays reserved for the
LibreOffice lookup of design 3.8 and may re-use `core/share/runner.py`.
This package is a place where Linux-only code is allowed, like `paths.py`:
PY-PRJ-2 and architecture.md 11 are updated in this commit to name `core/share/`.

| File | Content (each <= 300 lines) |
|---|---|
| `model.py` | `TargetId`, `ShareChoice`, `ShareTarget`, `ShareResult`, `ShareBackend` Protocol |
| `runner.py` | `run()` (short helper, captured, timeout, kill) and `launch()` (detached GUI program) |
| `service.py` | `ShareService`: picks the backend, adds `copy_file`, TTL cache, `share()` guard checks |
| `linux.py` | `LinuxBackend`: assembles targets from the pieces below, dispatches `share()` |
| `linux_env.py` | `LinuxEnv` dataclass of injectable probes (`which`, `run`, `launch`, `data_dirs`, `home`) and the real one `system_env()` |
| `linux_mail.py` | default mail handler detection, `mail_command()` |
| `linux_telegram.py` | Telegram flavour detection, `telegram_command()` |
| `linux_phone.py` | KDE Connect devices, `phone_command()` |
| `linux_files.py` | `show_in_folder` and `whatsapp_web` steps |
| `__init__.py` | re-exports `ShareService`, `ShareTarget`, `ShareChoice`, `ShareResult`, `TargetId` |

### UI (new, small)
- `ui/share_actions.py` (`Sharing`): the action, save-first flow, menu building, clipboard.
- `ui/share_worker.py`: runs discovery and sharing off the UI thread (`QThreadPool`).
- Modified: `ui/editing.py` (create `self.sharing = Sharing(window)`, call
  `self.sharing.refresh()` from `refresh()` and `retranslate()`), `strings/en.py`,
  `strings/ru.py`. `main_window.py` and `save_actions.py` are not changed.
- Docs: design.md 3.9 (`core/platform.py` -> `core/share/`), architecture.md 11 and
  PY-PRJ-2 (add `core/share/` to the allowed places).

## Interfaces

### model.py
```python
class TargetId(StrEnum):
    MAIL = "mail"; TELEGRAM = "telegram"; WHATSAPP_WEB = "whatsapp_web"
    PHONE = "phone"; SHOW_IN_FOLDER = "show_in_folder"; COPY_FILE = "copy_file"

@dataclass(frozen=True, slots=True)
class ShareChoice:            # one device of a target that needs a choice
    id: str                   # opaque, validated by the backend
    label: str                # shown as is (not translated), '&' escaped by the UI

@dataclass(frozen=True, slots=True)
class ShareTarget:
    id: str                   # TargetId value or a backend-specific id (task 8)
    label_key: str            # tr() key, e.g. "share.mail"
    available: bool           # at the moment of the check
    hint_key: str | None = None
    choices: tuple[ShareChoice, ...] = ()   # >1 -> UI shows a submenu

@dataclass(frozen=True, slots=True)
class ShareResult:
    ok: bool
    error_key: str | None = None    # tr() key when not ok
    notice_key: str | None = None   # tr() key shown in the status bar when ok
    copy_file: bool = False         # UI must put the file on the clipboard

class ShareBackend(Protocol):
    def targets(self) -> list[ShareTarget]: ...
    def share(self, target_id: str, path: Path, choice: str | None) -> ShareResult: ...
```
The UI builds its menu from `ShareService.targets()` and iterates `label_key`,
`hint_key`, `choices`; it never branches on a target id except `copy_file`
(Qt clipboard, which is OS-neutral).

### service.py
```python
class ShareService:
    def __init__(self, backend: ShareBackend | None = None,
                 clock: Callable[[], float] = time.monotonic, ttl: float = 3.0) -> None
    def targets(self, *, refresh: bool = False) -> list[ShareTarget]   # only available=True
    def share(self, target_id: str, path: Path, choice: str | None = None) -> ShareResult
```
- `backend=None` -> `LinuxBackend(system_env())` when `sys.platform` starts with `linux`,
  else an empty backend (no targets but `copy_file`). `__init__` does no I/O (PY-DEF-4).
- `targets()` = backend targets + `copy_file` (always available when the file exists),
  filtered by `available`, cached `ttl` seconds (<= 5). Called when the user opens the
  menu, so the cache only absorbs double clicks. No global state (PY-DEF-7): the service
  instance belongs to `Sharing`.
- `share()` first resolves `path = path.resolve()`; if it is not an existing regular file
  -> `ShareResult(False, "share.error.file")`. If `target_id` is not in the current
  `targets()` (re-checked, `refresh=True`) -> `ShareResult(False, "share.error.unavailable")`
  (program removed since the menu opened). `choice` must be one of the target's
  `choices[].id`, or `None` when it has fewer than two; else `share.error.unavailable`.
  `copy_file` returns `ShareResult(True, copy_file=True, notice_key="share.notice.copied")`.
  Never raises; logs `info "share target=%s ok=%s"` (target id only, PY-LOG-3).

### runner.py (the only place that starts processes)
```python
class LaunchStatus(StrEnum): STARTED; FAILED; NOT_FOUND

@dataclass(frozen=True, slots=True)
class RunResult: returncode: int | None; stdout: str    # returncode None: timeout or not started

def run(argv: Sequence[str], *, timeout: float = 2.0) -> RunResult
def launch(argv: Sequence[str], *, grace: float = 2.0) -> LaunchStatus
```
- Both: argument list, `shell=False`, `stdin=DEVNULL`; `argv[0]` is a bare program name or
  absolute path; the file path is always one separate list element, absolute (starts with
  `/` or a drive on Windows), never concatenated into another element except where a
  program's syntax requires `file://` URIs (built with `Path.as_uri()`, percent-encoded).
- `run()` is for short helpers (`xdg-mime`, `kdeconnect-cli --list-available`, `gdbus`).
  stdout captured (decoded `utf-8`, `errors="replace"`, truncated to 64 KiB), stderr
  discarded. On timeout the process is killed and waited (`returncode=None`). `OSError`
  -> `returncode=None`. Never raises.
- `launch()` is for GUI programs: `Popen(..., stdout/stderr=DEVNULL, start_new_session=True,
  close_fds=True)`; `wait(timeout=grace)`: exit 0 -> `STARTED`; exit != 0 -> `FAILED`;
  still running after `grace` -> `STARTED` (a GUI program or an `xdg-email` that waits for
  the mail window) and a daemon thread `proc.wait()`s it so no zombie stays. The program is
  never killed. `FileNotFoundError` -> `NOT_FOUND`, other `OSError` -> `FAILED`.
  The Windows/macOS `creationflags` equivalent of `start_new_session` is added in task 8
  inside this function.
- The UI thread never calls these; `ui/share_worker.py` does (see below).

### Linux backend: what is detected and the exact commands
All commands are lists. `P` = `str(path.resolve())`, `N` = `path.name`.

**Mail** (`linux_mail.py`)
1. `xdg-email` must be found by `which`; else Mail is not offered as attach.
2. `run(["xdg-mime", "query", "default", "x-scheme-handler/mailto"])` -> desktop id
   (stdout stripped). Empty / non-zero / timeout -> `kind = none`.
3. Find the file `<id>` in `applications/` of `$XDG_DATA_HOME` (default `~/.local/share`),
   each of `$XDG_DATA_DIRS` (default `/usr/local/share:/usr/share`), plus
   `~/.local/share/flatpak/exports/share`, `/var/lib/flatpak/exports/share`,
   `/var/lib/snapd/desktop` (de-duplicated, in that order). An id with `-` is also tried
   with `-` -> `/` (desktop-entry subdirectory rule). Not found -> `none`.
4. Parse `[Desktop Entry]` with `configparser` (`interpolation=None`, `strict=False`,
   case-sensitive keys; parse error -> `none`). `kind = browser` if `Categories` contains
   `WebBrowser`, or `MimeType` contains `x-scheme-handler/http` or `x-scheme-handler/https`,
   or `Exec` contains `--app=` (a web-mail app window), or the executable's base name is in
   `{firefox, chromium, chromium-browser, google-chrome, brave-browser, vivaldi, opera,
   microsoft-edge, epiphany, falkon, librewolf}`. Otherwise `kind = app`.
5. `app` -> target `mail` available, command
   `["xdg-email", "--utf8", "--subject", N, "--attach", P]`, run with `launch()`.
   `browser` / `none` -> target `mail` is **not** listed; `show_in_folder` and `copy_file`
   get `hint_key="share.hint.webmail"` ("attach it in your web mail"). The UI shows this
   hint once as a disabled line above them.
   The mail program's name is never needed or shown ("Mail" only).

**Telegram** (`linux_telegram.py`), first match wins, no guessing:
- native/deb: `which("telegram-desktop")` resolves outside `/snap/` ->
  `["telegram-desktop", "-sendpath", P]`.
- snap: `which` resolves under `/snap/bin/` (or `/var/lib/snapd/snap/bin/`) -> the same
  list with the resolved absolute program path as `argv[0]`.
- flatpak: directory `~/.local/share/flatpak/app/org.telegram.desktop` or
  `/var/lib/flatpak/app/org.telegram.desktop` exists and `which("flatpak")` ->
  `["flatpak", "run", "--file-forwarding", "org.telegram.desktop", "-sendpath", "@@", P, "@@"]`.
- none -> target not listed. Detection uses no subprocess. Launch with `launch()`.

**WhatsApp (web)** (`linux_files.py`): listed when `which("xdg-open")`. `share()` runs, in
order: (1) `launch(["xdg-open", "https://web.whatsapp.com/"])`, failure ->
`share.error.failed`; (2) the show-in-folder step below, its failure is ignored (logged at
debug) because the file is still copied; returns
`ShareResult(True, notice_key="share.hint.whatsapp", copy_file=True)`. `hint_key` on the
target is also `share.hint.whatsapp` (tooltip).

**Send to phone** (`linux_phone.py`): listed only if `which("kdeconnect-cli")` and
`run(["kdeconnect-cli", "--list-available", "--id-name-only"], timeout=2.0)` exits 0 and
yields at least one line `"<id> <name>"` (split once on whitespace). Id must match
`[A-Za-z0-9_]{1,64}` else the line is dropped; name has control characters removed and is
cut to 60 characters. Lines are paired and reachable devices only (that is what
`--list-available` returns). Choices = devices; one device -> the UI sends directly,
several -> submenu. Command: `["kdeconnect-cli", "--device", <id>, "--share", P]`, run with
`run(timeout=10)`: exit 0 -> `ShareResult(True, notice_key="share.notice.sent")`, else
`share.error.failed`. (Not `launch()`: the file transfer is done by the daemon, exit code
is meaningful.)

**Show in folder** (`linux_files.py`): always listed on Linux. Step A, if `which("gdbus")`:
`run(["gdbus", "call", "--session", "--timeout", "2", "--dest", "org.freedesktop.FileManager1",
"--object-path", "/org/freedesktop/FileManager1", "--method",
"org.freedesktop.FileManager1.ShowItems", f"['{uri}']", ""], timeout=4.0)` with
`uri = path.as_uri()` (percent-encoded, so `'` cannot appear). Exit 0 -> done.
Step B (no gdbus, or A failed): `launch(["xdg-open", str(path.parent)])`; failure ->
`share.error.failed`. Result `ShareResult(True)` (no notice; the file manager is visible).

**Copy file**: no backend work; see UI clipboard.

Availability of everything is computed in `LinuxBackend.targets()` per call; the only
subprocesses there are `xdg-mime` and `kdeconnect-cli` (each <= 2 s, normally < 100 ms).

### UI: `Sharing` (`ui/share_actions.py`)
- Action key `"share"` (text `tr("share")`, via `window._action`), inserted in the File
  menu before `recent_menu` after "Save as", and in the toolbar before `file_slot`
  (same pattern as `SaveActions`). Enabled iff a document is open (`refresh()`).
  Disabled while a discovery or share is in flight (no re-entrance).
- On trigger (`Sharing.start()`):
  1. `window.pages.editing_overlay.finish_text(commit=True)` else stop.
  2. If `document.path is None` or `not window.undo_stack.isClean()`: `QMessageBox`
     (title `share.title`, text `share.need_save`) with buttons Save (only if the path
     exists), Save as, Cancel. Save -> `window.editing.saving.save()`, Save as ->
     `saving.save_as()`. Cancel, close, or a `False` return -> **return, nothing is sent**.
     Success reloads the document, so the path is read from `window.document.path` after.
  3. `ShareWorker.discover(service)` runs `service.targets(refresh=True)` in a
     `QThreadPool`; on its signal the menu is built and `popup()`ed under the toolbar button
     (`toolbar.widgetForAction(action)`, bottom-left; window centre if hidden).
     Menu is created per use and `deleteLater`ed on `aboutToHide`.
  4. Menu items: one `QAction` per target (`tr(label_key)`, `setToolTip(tr(hint_key))`);
     a target with `choices` > 1 becomes a submenu of device labels (`&` -> `&&`).
     A disabled line with `tr(hint_key)` above the targets that carry
     `share.hint.webmail`. If no targets are available at all, only a disabled
     `share.none` line.
  5. On pick: `ShareWorker.share(service, target_id, path, choice)`; on `done(result)`:
     `not ok` -> `window._open_error(result.error_key)` (translated, existing dialog);
     `ok` -> if `copy_file` put the file on the clipboard (below) and show
     `notice_key` (or `share.notice.started`) with `statusBar().showMessage(..., 8000)`.
- Clipboard (`copy_file`): `QMimeData` with `setUrls([QUrl.fromLocalFile(str(path))])` and
  the data `x-special/gnome-copied-files` = `b"copy\n" + url` (file managers on GNOME/XFCE
  paste a file with it; the `text/uri-list` covers KDE and browsers). No plain-text path.
  Runs on the UI thread (Qt requirement); Wayland note under Risks.
- `ShareWorker`: `QRunnable` + a `QObject` with signals `targets_ready(list)` and
  `share_done(object)`. Exceptions in the runnable are caught at this boundary
  (`except Exception  # noqa: BLE001  # PY-ERR-2: worker boundary`), logged with
  `log.exception`, and turned into `ShareResult(False, "share.error.failed")` / an empty
  list. The window may be closed meanwhile: the signal receiver is the `Sharing` QObject
  child of the window, so a late signal is dropped with it.
- Strings (ru and en, same keys): `share`, `share.title`, `share.need_save`,
  `share.save`, `share.save_as` (reuse `save`/`save.as` if equal), `share.mail`,
  `share.telegram`, `share.whatsapp_web`, `share.phone`, `share.show_in_folder`,
  `share.copy_file`, `share.none`, `share.hint.webmail`, `share.hint.whatsapp`,
  `share.notice.copied`, `share.notice.sent`, `share.notice.started`,
  `share.error.failed`, `share.error.file`, `share.error.unavailable`.
  `share.phone` = "Send to phone (KDE Connect)" / "Отправить на телефон (KDE Connect)".
  `tests/test_i18n.py` key parity is the gate.

### How Windows and macOS plug in (task 8, no UI change)
Task 8 adds `core/share/windows.py` and `core/share/macos.py`, each a class that satisfies
`ShareBackend`, and one branch in `ShareService`'s backend choice (`sys.platform`); the
menu is built only from what `targets()` returns, and an unknown id just needs a
`share.<id>` string. Windows: `mail` through Simple MAPI (`MAPISendMailW` via `ctypes`,
offered when the registry default mail client advertises MAPI), `system_share` through
the Windows Share sheet, and `telegram` / `whatsapp` listed when the desktop apps are
installed (App Paths / URI handler registration) and launched through `runner.launch()`
(which gets the Windows `creationflags` there); `show_in_folder` is `explorer /select,P`.
macOS: `mail` via the default mail app (`open -a` / `osascript` with an argument list),
`system_share` for the share sheet (needs PyObjC or a helper: a **new dependency, asked
first in task 8**), Telegram and WhatsApp via `open -a`, `show_in_folder` is `open -R P`.
Both backends reuse `ShareTarget`/`ShareResult`, the service cache, the worker and the
clipboard code unchanged; `whatsapp_web` simply is not listed where the real app is.
`evernote_web` (task 6) is Linux-only in the same way: on Windows and macOS the real Evernote
desktop app or the system share sheet is used, and the web target is not listed where the
app is installed.

## Behaviour on failure
- Unsaved/no path: Save/Save as/Cancel first; cancel or failed save sends nothing. If the
  save dialog sequence ends with the file missing, `share.error.file`.
- File removed or moved between menu open and click: `share.error.file`, nothing started.
- Program uninstalled or default mail app changed since the menu opened: `share()` re-checks
  availability -> `share.error.unavailable`; the next menu open reflects the change.
- Launcher exits non-zero or cannot start: `share.error.failed` dialog (translated, no stderr,
  no path). A launcher that never exits is not waited on after `grace` (2 s) and is reported as
  started; the UI never blocks and no zombie remains. `run()` helpers are killed on timeout.
- Repeating a share simply opens another mail/chat window; the operation does not modify the
  PDF, so repeating or retrying after a crash is harmless. The PDF is never written by Share.
- Logs: target id, status; never the path, subject, device names or stderr (PY-LOG-3).
- Device ids from `kdeconnect-cli` are validated by regex before use as an argument value.

## Tests (tests/test_share_*.py; no real programs except the fake scripts)
All backend tests inject `LinuxEnv` fakes (a dict of programs for `which`, a scripted `run`,
data dirs in `tmp_path` with written `.desktop` files).
1. Mail discovery: no handler (empty output, non-zero, timeout); `firefox.desktop`
   (Categories WebBrowser) -> browser; a Gmail `--app=` entry -> browser; Thunderbird,
   KMail (`org.kde.kmail2.desktop`), Evolution -> app; `kde-foo.desktop` found as
   `kde/foo.desktop`; desktop file missing -> none; `xdg-email` missing -> not offered.
   Browser/none: `mail` absent, `show_in_folder` and `copy_file` carry `share.hint.webmail`.
   Changing the fake between two `targets(refresh=True)` calls flips the result; cache
   returns the old list inside `ttl` with a fake clock and refreshes after.
2. Telegram: absent; deb path; snap path (`/snap/bin/...`); flatpak dir present with and
   without `flatpak` on PATH; precedence native over flatpak.
3. KDE Connect: program absent; empty output; non-zero exit; one device; two devices
   (-> two choices); malformed id line dropped; control characters in a name removed.
4. Exact argv for every target with paths: plain, with spaces, Cyrillic
   (`Резюме 2026.pdf`), single and double quotes, `;` `$()` and a leading `-` in the name
   (argv equal to the expected list element-for-element; path is one element; the
   file URI in `gdbus` percent-encoded and quote-free; `xdg-email --subject` is `N`).
5. Runner with real fake scripts in `tmp_path`: exits 0 -> STARTED; exits 3 -> FAILED;
   never exits (`exec sleep 30`) -> STARTED within `grace + 1 s`, not killed, then the test
   kills it; missing program -> NOT_FOUND; `run()` with a never-exiting script returns
   `returncode None` within `timeout + 1 s` and the child is gone; stdout truncation.
6. Service: unavailable id, bad choice, missing file -> the right error key; `share`
   never raises when the backend raises (service wraps the backend call and returns
   `share.error.failed`); `copy_file` result; log output holds no path (`caplog`).
7. UI (pytest-qt, offscreen, fake `ShareBackend` injected into `window.editing.sharing`):
   unsaved/no path -> the Save-as/Save/Cancel box comes first and Cancel -> the backend's
   `share` is never called; Save as -> the saved path (not the old one) is passed; menu
   is built only from the fake backend's targets (a made-up id with its own label key appears,
   proving no hard-coded programs); two devices -> submenu; hint line only when set;
   failure result -> the translated error text; clipboard after `copy_file` holds the URL
   with spaces and Cyrillic and the gnome format; action disabled with no document; ru and
   en labels exist for all keys.
8. Gate: `ruff check`, `ruff format --check`, `mypy pdf_signer tests`, file size test.

**User's live check (KDE/Wayland)**: sign the CV, save, then: Share -> Mail opens the
system's default mail program (Thunderbird) with the PDF attached and the file name as subject;
Telegram opens the chat chooser with the file; WhatsApp (web) opens the site, the file is
selected in Dolphin and can be pasted/dropped in the page, the hint shows; Show in folder
selects the file; Copy file then paste in Dolphin and in a browser upload box; Send to phone
if the phone is paired. Also: change the default mail app to a browser in System Settings and
reopen the menu: Mail disappears and the web-mail hint appears. Edit the PDF without saving and
press Share: Save as is offered first and Cancel sends nothing.

## Risks
The user accepted that a delayed consumer such as Mail, Telegram, or KDE Connect can
reopen the original saved path after Share checks its file identity before dispatch or
clipboard publication. For this decision, the user assumed the file is in their own
folder and can be replaced only by a process running with their privileges. A private
snapshot would offer no protection against that process and could interfere with
Snap or Flatpak access and attachment naming. Share therefore retains the original
saved path and both identity checks.

- `xdg-email --attach` behaviour differs between desktops (KDE passes through the mailto
  handler; GNOME/XFCE use their own paths). It is what the user specified; the tester's note
  and the live check decide. No fallback to a named program (user rule).
- Browser detection is a heuristic on desktop-entry data; a mail app that also claims
  `http` would be treated as a browser (the safe side: Show/Copy are offered instead).
- Snap Telegram cannot read files outside the user's home or in hidden folders; flatpak needs
  `--file-forwarding` (used). These are confinement limits, reported only as a failed launch.
- Wayland clipboard: the file stays on the clipboard only while the app runs (the app owns the
  selection). The hint says to paste before closing; no clipboard manager is assumed.
- `gdbus ShowItems` needs a file manager that implements `org.freedesktop.FileManager1`
  (Dolphin, Nautilus, Nemo, Thunar do); the `xdg-open <folder>` fallback only opens the folder.
- Device names come from outside: shown as plain text (`&` escaped), never interpreted.
- The path is on the command line of a visible process (inevitable for these programs); it is
  not logged. PDF contents are never read here.
- Worker threads and Qt: only the runnable touches `core/share`; all widgets are used from the
  UI thread (signals are queued).

## Ask first
- Any new runtime dependency (for example PyObjC or `pywin32` in task 8; none in this task).
- Changing the Linux commands to a program-specific one (for example `thunderbird -compose`).
- Changing Save/Save as behaviour, the settings file, or the toolbar layout beyond one action.
- Raising a process timeout above 10 s or removing the detached launch.

## Steps (each leaves a passing gate)
1. `core/share/model.py`, `runner.py`, `service.py` (with an empty backend) and
   `tests/test_share_runner.py`, `tests/test_share_service.py`. Docs edits (design 3.9,
   architecture 11, PY-PRJ-2) are already in this commit.
2. Linux discovery and commands: `linux_env.py`, `linux_mail.py`, `linux_telegram.py`,
   `linux_phone.py`, `linux_files.py`, `linux.py`, with `tests/test_share_linux_*.py`
   (discovery and exact argv).
3. UI: `share_worker.py`, `share_actions.py`, the `editing.py` hook, strings ru/en,
   `tests/test_share_ui.py`. Then run the whole gate and the file-size test.
