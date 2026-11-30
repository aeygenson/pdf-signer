# Task 014 design: Share on macOS, Yahoo Mail (web), CI stability (10a-4)

Source: `docs/design/task-010.md` Step 6 and Q4 (approved), `docs/design.md` 3.9 and 8a.
Builds on tasks 10-13. The menu UI is not changed: it is built from `ShareService.targets()`.

## Goal
On the Mac, Share works: Mail (Apple Mail compose with the PDF), the system share services
(Messages, AirDrop, and any app with a sharing extension), Telegram/WhatsApp apps when installed,
Evernote (web), Show in folder (Finder), Copy file. A new item "Yahoo Mail (web)" appears on
Linux, Windows and macOS. Two flaky tests and the macOS LibreOffice install in CI are made robust.

## Out of scope
No change to Linux/Windows behaviour except the Yahoo item. No Windows share sheet. No `mailto:`
fallback. No app bundle/signing (10b). No redaction claims (whiteout stays a visual cover).
No new UI code, no new dependency except PyObjC. No Intel Mac.

## Changes

### 1. Yahoo Mail (web), all systems
- `model.py`: `TargetId.YAHOO_WEB = "yahoo_web"`.
- `linux_files.py`: `YAHOO_URL: Final = "https://mail.yahoo.com/"`; `yahoo_web(env, path)` =
  `web_target(env, path, YAHOO_URL, "share.hint.yahoo", "Yahoo Mail")`.
- `linux.py`, `windows.py`: a target after Evernote (`available=web_available` on Linux, `True` on
  Windows, `hint_key="share.hint.yahoo"`) and a `share()` branch, copying the Evernote pattern.
- `strings/ru.py`, `strings/en.py`: `share.yahoo_web` = «Почта Yahoo (веб)» / "Yahoo Mail (web)";
  `share.hint.yahoo` = ru «Создайте новое письмо и вставьте скопированный файл или перетащите PDF
  из папки, пока PDF Signer открыт.» / en "Create a new message and paste the copied file or drag
  the PDF from its folder while PDF Signer is open."
- `docs/design.md` 3.9: Yahoo item added (done in this design step).

### 2. macOS backend (Step 6), new files under `pdf_signer/core/share/`
- `pyproject.toml`: `"pyobjc-core==X; sys_platform == 'darwin'"` and
  `"pyobjc-framework-Cocoa==X; sys_platform == 'darwin'"`. X = the newest PyObjC release that has
  cp314 macOS arm64 wheels on PyPI (the developer checks; both the same version, exact pins). If
  none exists, stop with `needs_human`. `THIRD_PARTY.md`: add both, MIT.
- `macos_bridge.py` (the only file that touches PyObjC; loaded with `importlib.import_module`, so no
  import errors on Linux and no mypy stubs needed):
  - `@dataclass(frozen=True, slots=True) class ShareService: id: str; title: str`.
  - `class MacBridge(Protocol)`: `default_mail_bundle() -> str | None`;
    `services(path: Path) -> list[ShareService]`; `mail_usable(path: Path) -> bool`;
    `perform(service_id: str, path: Path, subject: str | None) -> bool`;
    `pasteboard_files() -> list[Path]` (used by tests).
  - `system_bridge() -> MacBridge | None`: `None` if `objc`/`AppKit` cannot be imported (logged
    without paths); the backend then shows no Mail and no share-sheet item.
  - Mail bundle: `NSWorkspace.URLForApplicationToOpenURL_(NSURL "mailto:")` then
    `NSBundle.bundleWithURL_().bundleIdentifier()`.
  - Services: `NSSharingService.sharingServicesForItems_([NSURL.fileURLWithPath_(str(path))])`;
    id = the service title, a repeated title gets `" (2)"` etc.; the list is remembered for
    `perform`. If the call fails or returns nothing, fall back to the named services
    `com.apple.share.Mail.compose`, `com.apple.share.Messages.window`,
    `com.apple.share.AirDrop.send`, kept only if `canPerformWithItems_` is true.
  - Mail: `NSSharingService.sharingServiceNamed_("com.apple.share.Mail.compose")`, `canPerform`,
    `setSubject_(path.name)`, `performWithItems_([NSURL])`. The path is only ever an `NSURL`.
  - `perform` must run on the main thread (AppKit). `ShareWorker` runs on a pool thread, so
    `perform` calls `PyObjCTools.AppHelper.callAfter(fn)` and waits on a `threading.Event`
    for at most 5 s for "perform was called". Timeout or exception -> `False` (-> `share.error.failed`).
    It does not wait for the user to finish in the sheet. Nothing blocks the GUI thread.
- `macos_files.py`: `OPEN = "/usr/bin/open"`; `show_in_folder(env, path)` launches
  `[OPEN, "-R", "--", str(path)]` (path absolute, else `share.error.failed`);
  `web_target(env, path, url, hint_key)` = `env.open_url(url)`, then reveal (failure only logged),
  result `ShareResult(ok=True, copy_file=True, notice_key=hint_key)` (same as `windows_files.web_target`);
  `find_app(probe, "Telegram.app" | "WhatsApp.app") -> Path | None` in `/Applications` then
  `~/Applications` (`probe.is_dir`); `launch_app(env, app, path)` = `[OPEN, "-a", str(app), "--", str(path)]`.
- `macos.py`: `MacBackend(env: HostEnv, bridge: MacBridge | None)`, same shape as `WindowsBackend`.
  `targets()` (re-probed on every call): 
  - `MAIL` available iff bridge present, default bundle is `None` or `com.apple.mail`, and
    `mail_usable(path)` is true. Another default mail app: Mail is hidden; that app is reachable only
    when it appears in the share-sheet submenu (it has a sharing extension). No `mailto:`.
  - `SHARE_SHEET` (new `TargetId.SHARE_SHEET = "share_sheet"`, label `share.system_share`,
    ru «Меню «Поделиться»…» / en "Share sheet…") with `choices` = the services as
    `ShareChoice(id, title)`; available iff there is at least one service. One choice = no submenu
    (existing UI rule).
  - `TELEGRAM`, `WHATSAPP` available iff the `.app` is found; they use `launch_app`.
  - `WHATSAPP_WEB`, `EVERNOTE_WEB`, `YAHOO_WEB`: always available; `SHOW_IN_FOLDER` always, with
    `share.hint.webmail` when Mail is unavailable (as Windows). Copy file is added by `ShareService`.
  - `share()`: unknown id or a choice not in the latest list -> `share.error.unavailable`; launch
    status `STARTED` -> ok, else `share.error.failed`.
  - The path is never put into script text; it is an argv element or an `NSURL`.
- `backends.py`: `HostOs.MACOS` -> `MacBackend(system_host_env(probe), system_bridge())`.
- `host_env.py` `_open_url`: add a `darwin` branch: `launch([OPEN, url]) == LaunchStatus.STARTED`.
  The Windows and Linux branches are unchanged.
- `ui/share_actions.py` is unchanged: Qt puts the file URL on the pasteboard (`setUrls`).

### 3. Flaky tests
- `tests/test_share_ui.py::test_launcher_failure_reaches_ui_without_blocking_it`: the child waits for a
  "go" file (poll 10 ms, hard cap 20 s) instead of `sleep(0.2)`; the test creates the file after the
  5 ms heartbeat fired, then `qtbot.waitUntil(..., timeout=30_000)`. The heartbeat assertion
  (`[False]`) stays, so a blocked GUI still fails; a real hang fails after 30 s with the error
  list in the message. (If the child needs more than the launcher's 2 s grace, the launcher reports
  STARTED and no error comes; the test must fail with a clear message, not wait.)
- `tests/test_convert_process.py`: probable cause is `Path("/proc/<pid>/stat").read_text()` raising
  `ProcessLookupError` (ESRCH on a process that exits during the read; not `FileNotFoundError`).
  `_running` must catch `FileNotFoundError` and `ProcessLookupError`. The developer first reproduces
  (`for i in $(seq 40); do pytest -q -k "children_and_removes[exit]"; done`) and checks the other
  candidate: `os.kill(pids[0], 0)` after the leader exits in "exit" mode (a not-yet-reaped leader
  would succeed) and whether `run_tree` kills the orphan group after the leader exits. A real bug
  in `runner.py` is fixed there; no retry loop around the whole test.

### 4. CI
- `.github/scripts/install-libreoffice-macos.sh` (called by the existing macOS step; `set -euo
  pipefail`, runs on Apple Silicon only):
  1. `brew install --cask libreoffice`, at most 2 tries with one `brew update` between. Success if
     `/Applications/LibreOffice.app/Contents/MacOS/soffice` exists.
  2. Fallback. Versions to try, in order: the cask version (`brew info --cask libreoffice
     --json=v2`, `.casks[0].version`, up to the first comma), then the previous stable and the
     newest from the directory listing `https://download.documentfoundation.org/libreoffice/stable/`
     (version dirs `^[0-9]+\.[0-9]+\.[0-9]+$`; at most 3 candidates, newest first).
  3. For each: in a fresh `mktemp -d` under `$RUNNER_TEMP`, `curl --fail --silent --show-error
     --proto '=https' --tlsv1.2 --retry 3 -o` the files
     `https://download.documentfoundation.org/libreoffice/stable/$V/mac/aarch64/LibreOffice_${V}_MacOS_aarch64.dmg`
     and the `.dmg.sha256` next to it. The hash file's first field must be 64 hex characters and equal
     `shasum -a 256` of the dmg; otherwise delete and try the next version. A missing hash file is a
     failure, never "skip verification".
  4. Verified: `hdiutil attach -nobrowse -readonly -mountpoint <tmp>/mnt`, copy `LibreOffice.app`
     to `/Applications` (`sudo` only if the plain copy fails; replace only that exact path),
     `hdiutil detach` in a `trap`. Check that `soffice` exists.
  5. Nothing verified/installed: `::error::` naming each version and the reason, exit 1. The step
     "Check LibreOffice is present" and `PDF_SIGNER_REQUIRE_LIBREOFFICE=1` stay.
- `tests/ci_screenshots.py` `_capture`: capture the share menu also for `cocoa`
  (`platform in ("windows","offscreen","cocoa")`), and require the Show in folder label on `windows` and `cocoa`.
  Artefact `share-<theme>.png` on macOS.

### 5. Docs
`docs/run-from-source.md`: Mac live check expanded (below) and the CI section (macOS now has the Share
menu screenshot and native tests). `docs/architecture.md`: the macOS modules and the bridge rule.

## Behaviour on failure
- PyObjC missing/import error: `system_bridge()` returns `None`; no Mail/Share-sheet item; everything else works; nothing hangs.
- Default mail app is not Apple Mail, or Apple Mail cannot compose: Mail hidden, Show in folder +
  Copy file with the web-mail hint. A `perform` timeout or exception is `share.error.failed` (a message, not a hang).
- `open` fails to start: `share.error.failed`. Web targets: if the URL cannot be opened, an error; if only the reveal
  fails, the clipboard and the hint still happen (same as Linux/Windows).
- Service chosen is no longer in the list: `share.error.unavailable`. Re-running any action is harmless
  (opens windows, never writes the PDF).
- CI installer: a download or checksum failure removes the temp dir and tries the next version; the job
  fails clearly when nothing verified installs.

## Tests
Linux-runnable (fake bridge, fake env), `tests/test_share_macos.py`:
- backend selection by `HostOs.MACOS`; targets list and order; Mail visible only for `None`/`com.apple.mail`
  and `mail_usable`; hidden for e.g. `org.mozilla.thunderbird`; no bridge -> no Mail/share sheet; app detection;
  webmail hint on Show in folder; unavailable id/choice; launch status mapping; a `perform` that raises or
  times out; subject = file name; main-thread dispatch is called (fake `callAfter`).
- argv checks (`["/usr/bin/open", "-R", "--", path]`, `-a app -- path`) and the `perform` path argument for
  names: spaces, Cyrillic, `"`, `'`, `$(touch x)`, backticks, `;` (the element equals the path exactly; no shell).
- Yahoo: target present on the Linux and Windows backends, URL `https://mail.yahoo.com/`, reveal + copy + hint
  (extend the Evernote tests), a Qt test of the clipboard and the hint like the Evernote one, string parity ru/en.
- The two flaky tests, and the full suite run three times in a row on Linux (shown in the notes).
- `test_code_quality` gate; wheel/metadata test that the PyObjC pins carry the darwin marker and Linux/Windows installs do not get them.

macOS runner (marked like `tests/test_share_windows_native.py`, `skipif` not darwin, and in `real_desktop`):
- PyObjC imports; `NSURL` round trip of the ugly names equals the path; `services()` returns unique non-empty
  titles (list logged; non-empty is not required on a VM); `default_mail_bundle()` does not raise.
- `show_in_folder` with an ugly name starts `/usr/bin/open -R` (STARTED); `open_url` is not run.
- Qt `setUrls` copy then `pasteboard_files()` returns the same file path (real pasteboard file URL).
- The open Share menu screenshot (`share-<theme>.png`) with Show in folder and Copy file.
- Not run in CI: `perform` of any service (it opens a window and would hang a headless runner).

Only the user can check (deferred live check, Mac expected 2026-12-07): Apple Mail compose with the PDF attached and
the file name as subject; the share-sheet entries and sending with Messages and AirDrop; Telegram/WhatsApp
apps (`open -a` hands the file over; whether the app shows a chat picker is unverified); Show in folder; Copy
file pasted into Finder and a chat; Yahoo Mail (web). `docs/run-from-source.md` steps 5 and 6 are rewritten to list these.

## Risks
- `sharingServicesForItems:` is deprecated since macOS 13 but works; the named-service fallback covers its removal.
- `perform` is fire-and-forget: a user cancel or a failure inside Apple's sheet is not seen (residual, documented).
- `open -a Telegram/WhatsApp <file>` behaviour is not provable without the apps; they also appear in the share
  sheet when installed. Two entries for one app is accepted.
- `callAfter` uses the default run-loop mode: while a menu is tracked it may be delayed; the 5 s cap turns that into an error.
- The checksum comes from the same host as the dmg: it protects against a corrupt or half-published file, not a
  compromised Document Foundation. Accepted for CI.
- Paths in logs: the bridge logs titles and counts only.

## Ask first
Any dependency besides the two PyObjC packages; a PyObjC package other than Cocoa; a change to the menu UI or
`ShareBackend`/`ShareTarget` fields; AppleScript/`osascript` for sharing; changing the LibreOffice "must be present" rule.

## Steps (one developer round)
1. Yahoo item (model, linux, windows, strings, tests); gate green.
2. PyObjC pins + `THIRD_PARTY.md`; `macos_bridge.py`, `macos_files.py`, `macos.py`, `backends.py`, `host_env.py`; fake-bridge tests.
3. The two flaky tests (reproduce, fix, three full-suite runs).
4. `ci_screenshots.py`, macOS native tests, the LibreOffice script and workflow step.
5. Docs (`run-from-source.md`, `architecture.md`); full suite three times and the gate.
Remaining rounds: fixes from real CI after the orchestrator pushes the branch.
