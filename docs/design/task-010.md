# task-010 (plan item 10a): Windows and macOS in the code, tests on three systems in CI

Source: `docs/design.md` 3.8, 3.9, 8a, section 10 item 10a; `docs/architecture.md`
"Cross-platform from the start"; `docs/python-guidelines.md`.
**Status: written with the architect's recommended answers to Q1-Q5 (see notes.md).
The developer starts only after the user accepts them.** If an answer is "no", the
architect changes the named section first.

## Goal

The program runs from source on Windows 10/11 and macOS 13+ (Intel and Apple Silicon)
with every feature working: data paths, opening `.docx/.doc/.odt/.rtf` through the
installed office program, sharing, "Open with" (argument and macOS open-file event),
themes, icons, Cmd shortcuts. GitHub Actions runs the full suite and the ruff/mypy gate
on Linux, Windows and macOS (both CPUs), and uploads screenshots of the real program
(light and dark) from the Windows and macOS runners. Linux behaviour does not change.

## Out of scope

- Installers, `.exe`/`.app`, file association, registration, code signing (task 10b).
- Windows system Share dialog (decision Q5), Evernote desktop apps, KDE Connect on
  Windows/macOS, Outlook-new/Graph APIs, any network call from the program.
- Running real Word, Pages, Mail, Telegram or WhatsApp in CI (not installed on runners).
- File logging (there is none today; if added later: `data_dir()/"logs"`).
- Migration of data; Linux paths do not change.
- Redaction topics (whiteout is a visual cover).

## Facts found in the code (not in the task text)

1. `core/share/runner.py:31` `run_tree` returns `FAILED` when `os.name != "posix"`, and
   `runner.launch` uses `start_new_session` (POSIX only). `process_group.py` uses
   `os.killpg`, `signal.SIGKILL`. Windows needs its own tree kill.
2. `core/converter_find.py` returns a `Converter` *launcher* (argv builder), not an
   object with `convert()`. LibreOffice profile, isolation and the process run live in
   `core/convert.py` (`_convert`, `build_argv`, `isolate_argv`, `network_namespace_launcher`).
3. `core/share/service.py:27` picks `LinuxBackend` only on Linux. `SavedFile` uses
   `st_dev/st_ino` (fine on Windows, Python 3.14).
4. `core/fsutil.py` already guards POSIX calls by `os.name == "posix"`, **but mypy does
   not narrow on `os.name`**. Under `--platform win32` it reports `os.geteuid`,
   `os.fchmod`, `os.O_DIRECTORY`, `os.O_NOFOLLOW`, `os.killpg`, `signal.SIGKILL`,
   `pwd`, `grp`. These must become `sys.platform != "win32"` checks (same behaviour).
5. Tests set only `HOME`. `Path.home()` on Windows reads `USERPROFILE`, so tests would
   write into the real profile. An autouse fixture must set all variables.
6. Shortcuts are literal `"Ctrl+X"` strings (`main_window._action`). Qt already maps
   `Ctrl` to Cmd on macOS. `ui/main_window.py` is 293 lines (limit 300).
7. `ui/viewer_actions.py:86` already uses the Qt (non-native) file dialog: no change.
8. `app.py` reads only `sys.argv[1]`; no `QFileOpenEvent` handling.
9. macOS: `/var` and `/tmp` are symlinks. `ensure_safe_parent` rejects symlinked
   ancestors. Paths used by the program (`~/Library/...`) are real directories; tests
   must use `tmp_path` (pytest resolves it) and never a raw `tempfile` path.

## Decisions (all six accepted by the user on 2026-11-29; recorded in docs/design.md 3.8 and 3.9)

Q6 (accepted): CI as proposed in section G (runner labels ubuntu-24.04, windows-2025, macos-15, macos-15-intel;
PyObjC has cp314 universal2 wheels).

| # | Decision | Where it matters |
|---|---|---|
| Q1 | Word on Windows is driven by **PowerShell** (`-EncodedCommand`, constant script, paths in environment variables). No pywin32/comtypes. | `office/word_windows.py` |
| Q2 | Network isolation is **not possible** for Word (Win, Mac), Pages, and LibreOffice on Win/Mac (Linux keeps `unshare`). Residual risk accepted; mitigations in section C. | Risks |
| Q3 | Word/Pages on macOS are the user's own shared apps: we kill our helper tree, close only *our* document, quit the app only if we started it. Pages opens only `.docx/.doc/.rtf`. | `office/*_macos.py` |
| Q4 | macOS share sheet via **PyObjC** (macOS-only dependency). Mail = Apple Mail compose service when Apple Mail is the default (or none set). | `share/macos*.py`, pyproject |
| Q6 | Word is used only for `.docx/.docm/.dotx` that pass a link-risk scan (no external links, fields, auto-update). `.doc/.rtf/.dot` skip Word (LibreOffice, links disabled; Pages on macOS still takes `.doc/.rtf` with no link updates). Reason: Word cannot be told per-open not to update links and we must not change its global setting. | `office/word_guard.py` |
| Q6 (round 2) | User accepted ("Yes, accept", 2026-11-29): Word is not used for `.doc/.rtf/.dot`, nor for docx with external links, fields, updateFields or an external template; these go to LibreOffice (Pages on macOS). `Options.UpdateLinksAtOpen` is never toggled. Developer implements as written above. | `office/word_guard.py` |
| Q5 | Windows **system Share dialog is deferred** (needs WinRT window interop, cannot be tested without a machine). Windows mail = Simple MAPI only; no MAPI client = webmail hint. | `share/windows*.py` |

## Changes

### A. OS knowledge: `core/platform.py` (new), `paths.py`

`core/platform.py` (≤300 lines) is the only module that decides "which OS" and reads
registries. It holds:

```python
class HostOs(StrEnum): LINUX="linux"; WINDOWS="windows"; MACOS="macos"; OTHER="other"
def current_os(platform: str | None = None) -> HostOs      # sys.platform: linux*, win32, darwin
@dataclass(frozen=True, slots=True)
class Probe:                       # injectable facts about the machine
    os: HostOs
    env: Mapping[str, str]         # os.environ copy
    home: Path
    which: Callable[[str], str | None]
    is_file: Callable[[Path], bool]
    is_dir: Callable[[Path], bool]
    registry: Callable[[str, str, str], str | None]   # (hive "HKLM"|"HKCU", key, value name; "" = default) -> str | None
def system_probe() -> Probe        # real values; registry reads winreg lazily, returns None off Windows
def windows_office_locations(probe) -> tuple[Path, ...]   # soffice.exe candidates
def macos_office_locations(probe) -> tuple[Path, ...]
```

- `registry` opens keys read-only, both 64- and 32-bit views, never raises (returns `None`).
  `winreg` is imported inside the function under `if sys.platform == "win32":`.
- Windows LibreOffice candidates, in order: `HKLM\SOFTWARE\LibreOffice\UNO\InstallPath`
  (value = program dir, add `soffice.exe`), `%ProgramFiles%\LibreOffice\program\soffice.exe`,
  `%ProgramFiles(x86)%\LibreOffice\program\soffice.exe`. First that `is_file`.
- macOS candidates: `/Applications/LibreOffice.app/Contents/MacOS/soffice`, then
  `~/Applications/LibreOffice.app/Contents/MacOS/soffice`. Detected with `is_file`, never guessed.
- `linux_office_locations` stays in `paths.py` unchanged.

`paths.py`: `_base_dirs()` chooses by `current_os()`:

| OS | `config_dir()` | `data_dir()` / `library_dir()` |
|---|---|---|
| Linux | as today (`XDG_CONFIG_HOME`/`~/.config`) | as today (`XDG_DATA_HOME`/`~/.local/share`) |
| Windows | `%APPDATA%\pdf-signer` (if `APPDATA` unset or relative: `~\AppData\Roaming\pdf-signer`) | same folder |
| macOS | `~/Library/Application Support/pdf-signer` | same folder |

Everything still resolves at call time. Settings, library, recent files live there; the
folder is one place per OS. `fsutil` keeps 0700/0600 on POSIX (macOS included) and skips
silently on Windows (already the case; only the mypy guards change, see fact 4).

### B. Process runner (`core/share/runner.py`, `process_group.py`, new `process_windows.py`)

- `run_tree(argv, *, timeout, cancel, env=None, capture=False)`; `TreeResult` gets
  `output: str = ""` (default keeps old callers). With `capture=True` stdout is
  captured through a temp file, limit 64 KiB, decoded UTF-8 `replace`; stderr always discarded.
- POSIX (Linux, macOS): unchanged (`start_new_session`, `killpg`).
- Windows: `process_windows.py` (ctypes, `kernel32`, imported lazily, `sys.platform == "win32"` guard):
  `Popen(creationflags=CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW | CREATE_SUSPENDED)`, then
  `CreateJobObjectW` + `SetInformationJobObject(JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
  JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)` + `AssignProcessToJobObject` BEFORE the main thread is resumed.
  Kill = `TerminateJobObject`, then `process.kill()` if the root is still alive, then `wait(5)` (as built in
  `runner.py`; no `taskkill` is used for the helper tree; `taskkill` remains only in the Word pid-file route of Step 4).
  If the job cannot be created or assigned, the suspended helper is terminated without ever being resumed
  (outcome-only log); it never runs outside a job (security fix, round 3).
  Descendants of a job member join the job, so a wrapper that exits early (soffice launcher)
  does not leak its child. There is no pre-assignment gap.
- `launch()`: POSIX unchanged. Windows: `creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP`
  instead of `start_new_session`. New keyword `ignore_exit_code: bool = False` (Explorer
  returns 1 on success): when true, `STARTED` as soon as the process exists.
- `run()`: on Windows add `creationflags=CREATE_NO_WINDOW`.
- All still `shell=False`, argv lists, bounded timeouts.

### C. Converters (`core/convert*.py`, `core/converter_find.py`, new `core/office/`)

New `core/convert_types.py`: `ConvertError`, `ConvertCancelled` (moved, re-exported from
`convert.py` so imports keep working), plus

```python
class ConverterUnavailable(ConvertError):  # key "convert.unavailable"
class OfficeConverter(Protocol):
    name: str                              # "libreoffice" | "word" | "pages" (logs, tests)
    suffixes: frozenset[str]               # lower-case, with dot
    def convert(self, src: Path, outdir: Path, cancel: Event | None, *, timeout: float) -> None:
        """Write outdir/<src.stem>.pdf. src is the private copy. Raise ConvertError,
        ConvertCancelled or ConverterUnavailable. Never touch anything outside src/outdir."""
```

`core/office/` (new package; allowed to know the OS, added to architecture.md):

| File | Content |
|---|---|
| `libreoffice.py` | `LibreOfficeConverter(launcher: Converter)`. Receives `_PROFILE_SETTINGS`, `build_argv`, `isolate_argv`, `network_namespace_launcher`, profile creation and the `run_tree` call **moved unchanged** from `convert.py`. Suffixes: all four. `Converter` (launcher dataclass) stays in `converter_find.py`. |
| `word_windows.py` | `WordWindowsConverter`: argv builder, constant PowerShell script, result mapping. |
| `word_macos.py` | `WordMacConverter` (AppleScript, Group Container workspace). |
| `pages_macos.py` | `PagesConverter` (AppleScript). Suffixes `.docx .doc .rtf` only. |
| `script_run.py` | `run_helper(argv, env, cancel, timeout) -> HelperResult(status, ...)` over `run_tree(capture=True)`; maps the last stdout line `PDFSIGNER:ok|unavailable|failed`; absent marker = failed. |

`converter_find.py` is the **one place** that selects per OS:

```python
def find_converters(suffix: str | None = None, *, probe: Probe | None = None) -> list[OfficeConverter]
def find_converter(suffix=None, *, probe=None) -> OfficeConverter | None   # first of the list
def find_libreoffice(*, probe=None) -> Converter | None                    # old find_converter, now per OS
def missing_converter_key(probe=None) -> str   # "convert.missing" | ".windows" | ".macos"
```

Order (design 3.8): Linux `[LibreOffice]` (existing Snap/Flatpak/PATH logic unchanged);
Windows `[Word, LibreOffice]`; macOS `[Word, Pages, LibreOffice]`. A converter is listed only
if detected without starting a process:
- Windows Word: `registry("HKLM", r"SOFTWARE\Classes\Word.Application\CLSID", "")` non-empty
  **and** `WINWORD.EXE` registered at `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Winword.exe`
  (default value is a file). Both required (the CLSID alone remains after a removal).
- Windows PowerShell path: `%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe`,
  must `is_file` (no PATH search, so a planted `powershell.exe` is not used).
- macOS Word: `/Applications/Microsoft Word.app` is a directory; Pages: `/Applications/Pages.app`
  (also `/System/Applications/Pages.app`); both also under `~/Applications`.
- `/usr/bin/osascript` must exist for Word/Pages.

`convert_to_pdf(source, *, cancel, timeout, converter=None)` keeps its signature. The
workspace, the private copy, `_has_office_format`, `_read_pdf` and logging stay. It loops
over `find_converters(suffix)` (or just `[converter]` when given): `ConverterUnavailable`
→ try the next; all unavailable → `ConvertError("convert.unavailable")`; none found →
`ConvertError(missing_converter_key())`. `ConvertCancelled` and other `ConvertError`
end the loop (a broken document is not retried in another program). Timeout is the
total budget (120 s), not per converter. The temp dir is removed with a retry
(`shutil.rmtree`, 5 tries × 100 ms) because on Windows a just-killed process may still
hold files; failure to remove logs a warning and does not hide the result.
`ui/convert_actions.py:46-49` uses `find_converter(path.suffix.lower())` and
`missing_converter_key()`; nothing else in the UI changes.

**Rules per converter** (the task-8 rules; "n/a" = cannot be met, covered by Q2/Q3):

| Rule | LibreOffice (Linux) | LibreOffice (Win/mac) | Word (Windows) | Word (macOS) | Pages |
|---|---|---|---|---|---|
| Source unchanged | private copy | same | private copy, opened read-only | private copy in container, read-only | private copy |
| No macros | profile `MacroSecurityLevel=3` | same | `AutomationSecurity=3` (ForceDisable) | `automation security` = force disable | no macros exist |
| No link update | profile settings | same | not updated; Word `Options` are **not** changed (they are saved globally); alerts off | same | Pages does not update links |
| Offline | `unshare --net` / Flatpak | **n/a** (`links-disabled`) | **n/a** | **n/a** | n/a |
| Tree kill on Cancel/timeout | process group | job object (assigned before resume; no taskkill-only fallback) | helper tree + the Word instance we created (pid file) | helper tree; Word not killed unless we started it | helper tree; Pages quit only if we started it |
| Temp dir removed | yes | yes (with retry) | yes | yes + container subfolder | yes |
| User's open app undisturbed | own profile | own profile | new hidden automation instance, never `GetActiveObject` | shared app: our document only, closed after | shared app: same |

**Word (Windows) script.** `word_windows.py` holds one constant Python string (the
script) and encodes it as UTF-16LE base64 for `-EncodedCommand`. argv:

```
[<powershell.exe>, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
 "-EncodedCommand", <base64>]
env = {**os.environ, "PDFSIGNER_SRC": str(src), "PDFSIGNER_OUT": str(outdir/(stem+".pdf")),
       "PDFSIGNER_PID": str(outdir.parent/"word.pid")}
```
No user text is ever inside the script; paths travel only in the environment
(proper UTF-16, no quoting layer, so spaces, Cyrillic, quotes and apostrophes are inert).
Script steps, in this order, each in `try/finally`:
1. `$ErrorActionPreference='Stop'`; list `WINWORD.EXE` PIDs (`Get-CimInstance Win32_Process`).
2. `New-Object -ComObject Word.Application`; on failure print `PDFSIGNER:unavailable`, exit 0.
3. Find the new `WINWORD.EXE` whose `CommandLine` contains `/Automation` and which was not in
   step 1; write its PID to `$env:PDFSIGNER_PID` (Python uses it to kill that process on
   Cancel/timeout: `taskkill /PID n /T /F`; if no file exists nothing else is killed).
4. `Visible=$false`, `DisplayAlerts=0`, `AutomationSecurity=3` (ForceDisable), then **read it back**; if it is not 3
   print `PDFSIGNER:unavailable` and quit (fail closed). All of this happens **before** step 5. **No `Options.*` changes.**

**Link-update guard (Word, both OS; security finding round 1).** `Documents.Open` has no per-call "do not update
links" switch, and `Options.UpdateLinksAtOpen` is a global user setting that we must not change. So the guard is a
**pre-open scan in Python** (`office/word_guard.py`, no OS code), run on the private copy before Word is started:
- `.docx`/`.docm`/`.dotx`: open as zip (size and entry-count limits, no extraction to disk). Word is refused
  (`ConverterUnavailable`, so the lookup falls to LibreOffice, which has `links-disabled`) when any of these is found:
  a relationship with `TargetMode="External"` whose type is not `hyperlink`; any `oleObject` with a link (`r:id` to an
  external target or `w:fldChar`/`instrText`/`fldSimple` containing `LINK`, `INCLUDEPICTURE`, `INCLUDETEXT`, `DDE`,
  `DDEAUTO`, `IMPORT`, `AUTOTEXT`); `w:updateFields` in `settings.xml`; an external `attachedTemplate`; a corrupt or
  oversized zip. Otherwise Word opens it.
- `.doc`, `.rtf`, `.dot` and anything not scannable: **Word is not used** (fall back to LibreOffice; if absent, the
  missing-converter message). Decision Q6 above.
- The scan is a pure function `word_link_risk(path) -> bool`; unknown means risk. Tests use crafted zips.

**macOS Word guard.** Same scan. In addition, the AppleScript, **before** `open`: saves the current
`automation security`, sets it to force disable, reads it back (not force disable: `PDFSIGNER:unavailable`, no `open`),
and restores the saved value in an `on error`/final block (the shared Word instance's settings are preserved). The test
checks the script text orders `set automation security` before `open` and contains the restore.
5. `Documents.Open(FileName, ConfirmConversions=$false, ReadOnly=$true, AddToRecentFiles=$false,
   PasswordDocument='x', PasswordTemplate='x', Revert=$false, WritePasswordDocument='x',
   WritePasswordTemplate='x', Format, Encoding, Visible=$false, OpenAndRepair=$false,
   DocumentDirection, NoEncodingDialog=$true)` (the dummy password turns a password prompt into an error).
   Open failure prints `PDFSIGNER:failed`.
6. `ExportAsFixedFormat(out, 17)` (wdExportFormatPDF), `Close(0)`, `Quit(0)`, release COM.
7. Print `PDFSIGNER:ok`.

**Word / Pages (macOS).** AppleScript constants (one `-e` per line, or a `.applescript` string in the
module), `on run argv` with `item 1 of argv` = source, `item 2` = output; paths are used only as
`POSIX file (item n of argv)`. argv: `["/usr/bin/osascript", "-e", line, …, src, out]` (paths are
absolute, so they start with `/` and cannot be taken as options). Behaviour:
- Remember `application "X" is running` before; `open` read-only; export/save as PDF; close **our**
  document `saving no`; `quit` only if the app was not running before.
- Errors are caught inside the script (`on error number n`): `-1743` (no Automation permission),
  `-600`/`-10810` (cannot launch) → `PDFSIGNER:unavailable`; other → `failed`.
- Word for Mac is sandboxed: it cannot read or write `/var/folders/...` without a permission
  prompt. `WordMacConverter` therefore works in a private subfolder
  `~/Library/Group Containers/UBF8T346G9.Office/pdf-signer-<random>/` (mode 0700; created and removed by
  Python; the private copy goes in, the PDF comes out, then Python moves the PDF to `outdir`).
  If the container folder does not exist: `ConverterUnavailable`. **Unproven; first thing the live check
  verifies.**
- Pages cannot read `.odt`; its `suffixes` exclude it, so `.odt` falls to LibreOffice.
- Cancel/timeout: kill the osascript group, then run one short cleanup `osascript` (2 s timeout)
  that closes the document of that name and quits the app only if we started it.

New strings (ru + en, parity test): `convert.missing.windows`, `convert.missing.macos`, `convert.unavailable`.
- en windows: "Install Microsoft Word or LibreOffice to open this document."
- en macos: "Install Microsoft Word or LibreOffice. Pages opens only .docx, .doc and .rtf."
- en unavailable: "Could not use the installed office program. Close it and try again, or install LibreOffice. On macOS, allow control in System Settings → Privacy & Security → Automation."
- `convert.missing` (Linux) text unchanged. ru texts written by the developer, same meaning.

### D. Share (`core/share/`)

One selection point: new `core/share/backends.py`:
`default_backend(probe: Probe | None = None) -> ShareBackend | None` (Linux → `LinuxBackend`,
Windows → `WindowsBackend`, macOS → `MacBackend`, other → None). `ShareService.__init__`
calls it (replacing the `sys.platform.startswith("linux")` branch). `ShareBackend`, `ShareService`,
`ui/share_actions.py` menu code: **unchanged**. `LinuxBackend` and `LinuxEnv`: unchanged.

New `TargetId` members: `WHATSAPP = "whatsapp"` (desktop app), `SYSTEM_SHARE = "system_share"`
(macOS submenu through `choices`). New strings: `share.whatsapp`, `share.system`,
`share.hint.whatsapp_app`, `share.error.mail_unsupported` (not needed if hidden; omit if unused).

New `core/share/host_env.py`: `HostEnv(probe, run, launch, open_url, python)` + `system_host_env()`.
`open_url`: Windows `os.startfile(url)` (ShellExecute, only fixed constants: the two https URLs
and `whatsapp:`; never user text), macOS `["/usr/bin/open", url]`. All other launches go through
`runner.launch/run` with argv lists.

**Windows (`windows.py`, `windows_mail.py`, `windows_mapi.py`, `windows_apps.py`, `windows_files.py`).**

| Target | Available when | Action |
|---|---|---|
| mail | default Simple MAPI client: `HKCU\Software\Clients\Mail` (else `HKLM`) default value = name; `HKLM\Software\Clients\Mail\<name>` has `DLLPathEx` or `DLLPath` that `is_file` | `launch([sys.executable, "-I", "-m", "pdf_signer.core.share.windows_mapi", str(path)])` in a **helper process**: `MAPISendMailW(0, 0, msg, MAPI_LOGON_UI | MAPI_DIALOG, 0)` with subject = file name and one attachment (`lpszPathName` = path, `lpszFileName` = name). Exit 0 = ok. Process alive after the 2 s grace = started (compose window open); non-zero exit = `share.error.failed`. A hung client cannot hang the program. |
| telegram | `Telegram.exe` found: exe from `HKCU\Software\Classes\tg\shell\open\command` (leading quoted path) or `%APPDATA%\Telegram Desktop\Telegram.exe`; **basename must equal `Telegram.exe`** and `is_file` | `launch([exe, "-sendpath", str(path)])` |
| whatsapp (app) | `HKCU/HKLM\Software\Classes\whatsapp` URL handler key exists | `open_url("whatsapp:")`; result `copy_file=True`, notice `share.hint.whatsapp_app`; also reveal in folder (like Linux `web_target`) |
| whatsapp_web, evernote_web | always | `open_url(URL)` + reveal + `copy_file=True` (same as Linux `web_target`) |
| show_in_folder | always | `launch(["explorer.exe", "/select,", str(path)], ignore_exit_code=True)`. `explorer.exe` is called by name from `%SystemRoot%\explorer.exe` (absolute). Hint `share.hint.webmail` when mail unavailable. |
| copy_file | always (service adds it) | clipboard URL list; Qt writes `CF_HDROP` |

`windows_mapi.py` defines the ctypes structures (`MapiMessage`, `MapiFileDescW`) at module level
(valid on any OS) and loads `mapi32` only inside `main()`.
`SYSTEM_SHARE` is not offered on Windows (Q5).

**macOS (`macos.py`, `macos_mail.py`, `macos_services.py`, `macos_apps.py`).**

| Target | Available when | Action |
|---|---|---|
| mail | default `mailto` handler (plist `~/Library/Preferences/com.apple.LaunchServices/com.apple.launchservices.secure.plist`, `LSHandlers` entry with `LSHandlerURLScheme == "mailto"`, key `LSHandlerRoleAll`) is absent or `com.apple.mail`; `/System/Applications/Mail.app` exists; the service `com.apple.share.Mail.compose` is in the services list. Handler a browser bundle id (Safari, Chrome, Firefox, Edge, Brave, Arc, Opera, Vivaldi, Orion) = webmail: hidden + hint. Another native mail app: hidden, reachable through the Share submenu if it provides a sharing extension. | perform the compose service with the file |
| system_share | services list for the file is non-empty | submenu (`choices` = (service id, title) pairs: Messages, AirDrop, Notes, WhatsApp/Telegram extensions, …); `share(choice)` performs that service |
| telegram | `/Applications/Telegram.app` or `/Applications/Telegram Desktop.app` (also `~/Applications`) | `launch(["/usr/bin/open", "-a", app, str(path)])` |
| whatsapp (app) | `/Applications/WhatsApp.app` (or `~/Applications`) | `launch(["/usr/bin/open", "-a", app])`, `copy_file=True`, reveal, notice `share.hint.whatsapp_app` |
| whatsapp_web, evernote_web | always | `open_url` + reveal + copy, as Linux |
| show_in_folder | always | `launch(["/usr/bin/open", "-R", str(path)])` |

`macos_services.py`: `ServiceBridge` Protocol (`list_services(path) -> list[tuple[str,str]]`,
`perform(service_id, path) -> bool`) and `PyObjCBridge`. PyObjC is imported with
`importlib.import_module` inside `__init__` (typed `Any`, no mypy stubs needed); `ImportError` → no
bridge → `mail`/`system_share` hidden. The bridge builds `NSURL.fileURLWithPath_` and calls
`NSSharingService.sharingServicesForItems_` (deprecated since macOS 13 but present; if Apple removes it the list is
empty and the items hide: a safe failure) and `sharingServiceNamed_(...).performWithItems_`. AppKit is
main-thread only and `ShareBackend.share` runs on a pool thread, so the bridge hops to the main thread with
`Foundation.NSObject.performSelectorOnMainThread` (PyObjC `AppHelper.callAfter`) and waits for the result with
a 5 s timeout (timeout = `share.error.failed`). The Qt cocoa event loop is the main run loop. Listing is
done inside `targets()` (called on the worker thread every time the menu opens) with the same hop.

Both backends return `ShareResult` exactly as `LinuxBackend` does; backend exceptions are
caught by `ShareService.share` (already). Logs: `share target=… ok=…` only.

### E. Open with, shortcuts (`app.py`, new `ui/open_events.py`, new `ui/shortcuts.py`)

- `app.py`: extract `create_window(app, settings) -> MainWindow` (the body of `main()` up to `show()`),
  used by `main()` and the CI screenshot script. Argument rule: the first `sys.argv[1:]` item not starting with `-`
  is opened after the event loop starts (as today, via `QTimer.singleShot(0, …)`). Works for Windows
  "Open with" (path in argv).
- `ui/open_events.py`: `FileOpenFilter(QObject)` installed with `app.installEventFilter` **before** the
  window exists. On `QEvent.Type.FileOpen`: take `QFileOpenEvent.file()`; empty (URL-only event) → ignore.
  Paths with suffix `.pdf` or `is_convertible` → queue; window ready → `QTimer.singleShot(0, lambda: window.open_pdf(path))`;
  other suffix → `window._open_error("error.invalid")`. `attach(window)` flushes events queued before
  the window was ready. Returns `True` (event consumed). The filter is installed on all OS (the event only
  ever arrives on macOS).
- `ui/shortcuts.py`: `sequences(key: str, literals: tuple[str, ...]) -> list[QKeySequence]` returns
  `QKeySequence.keyBindings(std)` for actions with a standard key (open→Open, quit→Quit, save→Save,
  save.as→SaveAs, undo→Undo, redo→Redo, find→Find, find_next→FindNext, find_previous→FindPrevious,
  zoom_in→ZoomIn, zoom_out→ZoomOut) **plus** the existing literals, de-duplicated, so Linux keeps every
  current shortcut. `MainWindow._action` changes by one line (`action.setShortcuts(sequences(key, shortcuts))`).
- Shortcuts that change: on macOS every `Ctrl+…` is `Cmd+…` (Qt does it); Redo is also `Cmd+Shift+Z`; find next/previous
  are `Cmd+G` / `Cmd+Shift+G`; F-key shortcuts (F3, F4) need the Fn key on Mac keyboards; Ctrl+wheel zoom becomes
  Cmd+wheel. Nothing changes on Windows. These lines go into `docs/run-from-source.md`.
- Themes (Fusion + palette), SVG icons, bundled fonts, `QProgressDialog`, message boxes: no code change expected.
  CI screenshots are the evidence. If a platform shows a defect, the developer fixes it inside `ui/`/`themes.py` and
  reports it.

### F. Typing and tests infrastructure

- `core/fsutil.py`, `process_group.py`, `runner.py`: replace `os.name == "posix"` by
  `sys.platform != "win32"` wherever a POSIX-only API follows. Behaviour identical.
- `tests/test_code_quality.py`: ruff check/format run as today; mypy runs **three times**,
  `--platform linux`, `--platform win32`, `--platform darwin`, on every host, so Linux CI covers all three views.
- `tests/conftest.py`: (1) autouse fixture `isolated_home` sets `HOME`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`,
  `XDG_CONFIG_HOME`/`XDG_DATA_HOME` (removed) to `tmp_path` subfolders; (2) offscreen is set only when
  `PDF_SIGNER_REAL_DESKTOP` is not set; (3) marker `real_desktop` (skipped unless that variable is set).
- New `tests/platform_marks.py`: `posix_only`, `windows_only`, `macos_only`, `needs_libreoffice`
  (skip with reason; when `PDF_SIGNER_REQUIRE_LIBREOFFICE=1` a missing LibreOffice **fails** instead of skipping, so
  CI cannot pass silently). Existing POSIX-assuming tests (modes, symlinks, `pwd/grp`, `unshare`, `install.sh`,
  `/tmp` literals) get `posix_only` with a reason. The developer finds them by reading, since CI cannot be run locally.
- New dependency for macOS only: see "Ask first".

### G. CI (`.github/workflows/ci.yml`, `tests/ci_screenshots.py`, docs)

Workflow (no secrets, no publishing, `permissions: contents: read`, `concurrency` cancels older runs of
the same ref, `timeout-minutes: 30`): triggers `pull_request` and `push: branches: [main]`.

Matrix (all `fail-fast: false`; the architect's knowledge of labels is from mid-2026 and the developer cannot
check them; if a label is unknown the job fails at once and the orchestrator reports it):

| id | runs-on | notes |
|---|---|---|
| linux | `ubuntu-24.04` | apt: `libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1 libreoffice-writer`; offscreen |
| windows | `windows-2025` | `choco install libreoffice-fresh -y`; real desktop |
| macos-arm | `macos-15` (Apple Silicon) | `brew install --cask libreoffice`; real desktop |
| macos-intel | `macos-15-intel` | same |

Steps per job: `actions/checkout`, `actions/setup-python` (`python-version: "3.14"`, pip cache),
`pip install -e ".[dev]"`, assert LibreOffice is present (`soffice` path exists, job fails if not),
`pytest -q` (offscreen, `PDF_SIGNER_REQUIRE_LIBREOFFICE=1`, `-m "not real_desktop"` implied by the skip),
then on Windows/macOS: `pytest -q -m real_desktop` with `PDF_SIGNER_REAL_DESKTOP=1`, then screenshots, then
upload. First-party actions only (`actions/checkout`, `actions/setup-python`, `actions/upload-artifact`), pinned
to a major tag (the developer notes that SHA pinning needs network access they do not have).
The ruff/mypy gate is part of `pytest` (`test_code_quality`) on every OS.

**Screenshots** (`tests/ci_screenshots.py`, run as `python tests/ci_screenshots.py --out shots --expect-platform windows|cocoa|offscreen`):
1. Generate a sample PDF with PyMuPDF (3 pages, Latin + Cyrillic text) in a temp dir; temp `HOME`/`APPDATA`.
2. `QApplication` on the **real** platform; abort with an error if `app.platformName()` ≠ `--expect-platform`.
3. `create_window`, open the sample, run the event loop until the first page is rendered (bounded, 20 s, else fail).
4. For `light` then `dark` (`settings.theme`, `apply_settings`): grab the main window (`window.grab()`),
   grab the toolbar, open the File menu (`menu.popup`) and grab it, close it. Also an OS-level full-desktop capture:
   Windows `powershell.exe` + `System.Drawing` `CopyFromScreen`; macOS `/usr/sbin/screencapture -x`.
5. Fail (exit ≠ 0) when a file is missing, not a valid PNG, or when an in-process image has fewer than 8
   distinct colours or width < 600. The workflow step has no `continue-on-error`.
6. Files: `main-light.png`, `main-dark.png`, `toolbar-light.png`, `toolbar-dark.png`, `menu-light.png`,
   `menu-dark.png`, `desktop-light.png`, `desktop-dark.png`. Artifact names `screenshots-linux`, `screenshots-windows`,
   `screenshots-macos-arm`, `screenshots-macos-intel`; `if: always()` upload so a failed run still shows what was taken;
   `retention-days: 14`. Native title bars appear only in the OS-level captures.

### H. Real-OS tests marked `real_desktop` or `windows_only`/`macos_only` (run on the matching runner)

See Tests. Evidence list is in the section "What CI proves".

### I. Docs

- `docs/run-from-source.md` (new, written by the architect now): install, run, live-check steps per OS.
- `docs/architecture.md`: §11 rule lists `core/office/`; §2 row "6 Windows + macOS" points to this task. Done now.
- After the user accepts Q1-Q5 the architect updates `docs/design.md` 3.8/3.9 with the final decisions.

## Interfaces (summary)

`HostOs`, `Probe`, `system_probe`, `current_os` (core/platform.py); `OfficeConverter`, `ConverterUnavailable`
(core/convert_types.py); `find_converters`, `find_converter(suffix, *, probe)`, `find_libreoffice`,
`missing_converter_key` (converter_find.py); `run_tree(..., capture=)`, `TreeResult.output`,
`launch(..., ignore_exit_code=)`; `default_backend`; `HostEnv`; `WindowsBackend`, `MacBackend`
(both implement `ShareBackend`); `ServiceBridge`; `FileOpenFilter`; `sequences`; `create_window`.

## Behaviour on failure

- No converter → translated per-OS message (`convert.missing*`); nothing is created.
- Converter unavailable (cannot start Word/Pages, no Automation permission, no Group Container) → next converter;
  none left → `convert.unavailable`.
- Document broken, password-protected, empty PDF → `convert.failed` (no fallback to another program).
- Cancel → `ConvertCancelled`, trees killed, temp dir removed, status "Conversion cancelled".
  Timeout (120 s total) → `convert.timeout`. Running again starts from a fresh temp dir.
- Crash of our process in the middle: leftover `pdf-signer-convert-*` in the OS temp dir (as on Linux today) and, on macOS
  Word, a leftover `pdf-signer-*` folder in the Office container; both are removed at the next conversion start
  (best-effort cleanup of folders older than 1 h with our prefix) — add to `convert_to_pdf`.
- Share: any launch error → `share.error.failed`; helper timeouts bounded; the UI never waits on a helper.
- Open event for a missing/unsupported file → the usual "cannot open" message box; the current document stays.
- Paths with a `registry` or plist that is unreadable/corrupt → the item is hidden, no exception.

## Tests

Common rule: every per-OS branch is tested on every OS by substitution (`Probe` with `os=...`, fake `run/launch`,
fake `run_tree`); the real-OS tests below run only on their runner.

Unit (all OS):
1. `paths`: each OS with a fake `Probe`/env: APPDATA set, unset, relative; macOS path; Linux XDG unchanged; call-time resolution.
2. `converter_find`: order and detection per OS; Word registry present/absent; powershell path missing; `.odt` with Pages only → LibreOffice or missing;
   Linux unchanged (existing tests adapted to `find_libreoffice`).
3. Exact argv/env/script for each converter with names `a b.docx`, `Договор №1.docx`, `it's.docx`, `q"uote.docx`, `a;b&c$d.docx`, `-x.docx`:
   the script constant contains none of them; the env/argv contains them verbatim as one element; `-EncodedCommand` decodes to the constant script.
4. Result mapping: `PDFSIGNER:ok/unavailable/failed/missing marker`; fallback chain; all-unavailable; cancel and timeout stop the chain.
5. Cancel/timeout kill the tree: fake `run_tree`; Windows job object logic with a fake kernel (functions injected);
   pid-file kill command (`taskkill` argv) built correctly; Group Container folder removed.
6. `run_tree` `capture`; `launch(ignore_exit_code=True)`.
7. Share: `targets()` per OS with fakes (MAPI present/absent/DLL missing; Telegram exe wrong basename rejected; registry unreadable;
   plist with browser/Apple Mail/other; bridge missing/empty); exact argv of every `share()`; hint `share.hint.webmail` when mail missing;
   `default_backend` selects per OS; `ShareService` unchanged behaviour.
8. `windows_mapi` structure build (fields, subject, attachment) on any OS; `macos_services` with a fake bridge incl. timeout.
9. `FileOpenFilter`: event before window ready is queued and opened; `.pdf`, `.docx` open; `.txt` → error; empty file → ignored; a
   second event while busy does not crash.
10. `shortcuts.sequences`: Linux literals preserved; macOS-style standard bindings added (patched `keyBindings`).
11. i18n parity and placeholders; every new key used; file size ≤300 (existing test).
12. `test_code_quality`: ruff and mypy ×3 platforms.

Real OS (run on the runner, details in "What CI proves"):
- Windows (also): a native test makes a directory junction (`mklink /J`, no admin needed) used as an ancestor of the
  private storage/save target; the code must refuse, and a sentinel file in the junction target stays untouched. Same on
  macOS with a symlink ancestor (the existing POSIX symlink cases must run there, not be skipped).
- Word guard: crafted docx (external OLE link, `INCLUDEPICTURE`, `updateFields`, external template, plain hyperlink only,
  corrupt zip, `.doc`/`.rtf`) → expected risk/no-risk; a risky file never reaches the Word argv (fake runner not called).
- Windows: real `%APPDATA%` path; settings and library round-trip in it; real job-object kill of a grandchild; PowerShell wrapper with a
  trivial script echoes an env path with spaces/Cyrillic/quotes unchanged; the Word script reports `unavailable` when Word is absent (skipped when present);
  `mapi32.dll` exports `MAPISendMailW`; registry read of a known key; `explorer.exe /select,` starts; Qt clipboard URL list readable by
  `Get-Clipboard -Format FileDropList`; LibreOffice detection and conversion (spaces, Cyrillic, apostrophe), cancel and timeout leave no
  `soffice` process with our workspace in its command line.
- macOS: real path; `killpg` kill; `osascript` echoes a tricky argv path; Pages/Word detection returns "absent" on the runner;
  `open -R` starts; clipboard URL list via `osascript`; `PyObjCBridge.list_services` returns a list without raising; synthetic `QFileOpenEvent` on the
  cocoa platform opens the document; LibreOffice conversion as above.
- Linux: existing suite; real LibreOffice conversion now required in CI.

Deferred live check (the user; steps are in `docs/run-from-source.md`): Word and Pages end to end, MAPI send into a real client, share sheet UI,
Telegram/WhatsApp, Dock drop, Word sandbox, look on HiDPI and system dark theme.

## What CI proves and what it does not

> Status after task 11: the workflow `.github/workflows/ci.yml` and `tests/ci_screenshots.py` exist (see `docs/design/task-011.md`).
> Rows for Word, Pages, share, PyObjC and MAPI describe later tasks (4-6) and are proven only once those exist. "Open with" from
> Explorer/Finder is proven only by the unit test of the argv rule and a synthetic `QFileOpenEvent`; the screenshots are Qt
> window grabs plus an OS-level desktop capture, on Windows and macOS only (Linux is offscreen, no screenshots uploaded).

| Proven by real runners | Still unproven until the live check |
|---|---|
| Data paths, private storage and atomic save on real NTFS/APFS (reparse and symlink checks) | Word (Win/Mac) and Pages export end to end, macros/links really off |
| Process-tree kill (job object, killpg) | Word pid-file kill finds the right `WINWORD.EXE` |
| PowerShell/osascript argument transport of hard file names | Word for Mac sandbox (Group Container route) |
| "Word/Pages absent" detection and the fallback to LibreOffice | Automation permission prompt text on macOS |
| LibreOffice conversion, detection paths, cancel and timeout on all 3 OS | Simple MAPI sending into a real mail client |
| `explorer /select`, `open -R` start; file clipboard format | Share sheet UI and its services; Telegram/WhatsApp behaviour |
| PyObjC bridge loads and lists services; `mapi32` exports | Real Dock drop / double-click (`QFileOpenEvent` is proven only synthetically) |
| Real Qt windows/cocoa platform: window, toolbar, menu, both themes (screenshots) | System dark theme, HiDPI sharpness, installed font look |
| ruff + mypy clean for all three platform views | Behaviour on Windows 10 vs 11 |

## Risks

- **Network (Q2).** Word and Pages may fetch remote images or templates the document refers to; LibreOffice on Windows/macOS
  runs `links-disabled` (profile settings) not isolated. No admin-free per-process network block exists on Windows; macOS
  `sandbox-exec` is deprecated and not used. Residual risk is the same class as opening the file in Word yourself.
- **Word on Windows (Q1)**: `New-Object -ComObject` is assumed to start a new instance (not attach to the user's). Unproven
  until the live check. The pid-file race (user starts Word in the same second) is accepted. Group policy can block
  `-EncodedCommand`/PowerShell: then Word is `unavailable` and LibreOffice is used.
- **Word for Mac sandbox** may still prompt; the prompt would hang until the 120 s timeout, then `convert.timeout`.
- **Pages** shows a window and may steal focus; it may show a "missing fonts" sheet that blocks until timeout.
- Windows CI gate: existing tests have POSIX assumptions I could not list exhaustively; the first CI run may need fixes.
  The orchestrator reads the CI run before the live check.
- `NSSharingService.sharingServicesForItems_` is deprecated; Apple may remove it. Items then hide (safe).
- Applied-once-per-OS knowledge in this design (registry keys, container folder ID `UBF8T346G9.Office`, Telegram `-sendpath`) is from
  memory of public documentation; the developer must say in notes.md which of these could not be confirmed.
- AGPL/licences: PyObjC is MIT; add it to `THIRD_PARTY.md`.
- Security checks for the security role: no user text in script constants; `powershell.exe`, `osascript`, `open`, `explorer.exe` by absolute path;
  `Telegram.exe` basename check; helper processes get argv only; logs carry suffix and outcome only (PY-LOG-3, also in
  the Windows kill and macOS cleanup paths); no `shell=True`; `os.startfile` only with constants.

## Ask first (developer stops with `needs_human`)

- Any runtime dependency other than the one approved for Q4 (`pyobjc-core` and `pyobjc-framework-Cocoa`, exact pins, marker
  `sys_platform == "darwin"`). If no cp314 macOS wheels exist for the pinned versions, stop.
- pywin32/comtypes/winrt packages (not wanted).
- Changing stored data, settings fields, or the `ShareBackend`/`ShareService` public interface beyond the additions above.
- Changing the CI trigger set, adding secrets, publishing anything, or non-first-party actions.
- Making the OS-level screenshot optional (it must fail the job; if macOS `screencapture` cannot work on the runner, stop and report).

## Steps (one developer round each; each ends green on Linux)

> Scope change (user, 2026-11-29, "Split into tasks"): task-010 = Steps 1-3 only, plus the round-3 Security fixes (job containment before run; bounded ZIP central directory). Steps 4-8 are later tasks that reuse this design.


1. **Platform base**: `core/platform.py`, `paths.py` per OS, `sys.platform` guards (fact 4), conftest isolation + marks,
   `test_code_quality` ×3 platforms, mark existing POSIX-only tests. Tests: A, F.
2. **Runner**: Windows job object, `capture`, `ignore_exit_code`, detach flags, fake-kernel tests.
3. **Converter refactor**: `convert_types`, `office/libreoffice.py`, `converter_find` per OS (LibreOffice only), chain in
   `convert_to_pdf`, strings, `ConvertActions` key. Existing Linux tests stay green.
4. **Word/Pages**: `script_run`, `word_windows`, `word_macos`, `pages_macos`, unavailable fallback, stale-folder cleanup, tests with exact argv.
5. **Windows share**: `host_env`, `backends`, Windows backend, MAPI helper, apps, files, strings, tests.
6. **macOS share**: PyObjC pin (after approval), `macos*.py`, tests with fake bridge.
7. **Open with and shortcuts**: `create_window`, `FileOpenFilter`, `shortcuts`.
8. **CI**: workflow, `tests/ci_screenshots.py`, `real_desktop` tests, LibreOffice install and presence check; developer's notes list what ran locally
   (Linux only) and what only CI can show.
