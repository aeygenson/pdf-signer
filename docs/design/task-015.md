# task-015 (plan item 10b): installers for Windows and macOS, file associations, builds in CI

Source: `docs/design.md` item 10b and 3.8, `docs/architecture.md` row "10b installers",
`docs/design/task-010.md` (out of scope list), `docs/python-guidelines.md`,
`docs/run-from-source.md`. User decisions of 2026-11-30: unsigned for now, macOS arm64
only, Windows x64, office programs stay external.

**Status: round 2. Tools accepted by the user in round 1. "Round 2 amendments" win over the text above.**

## Goal

A user on Windows installs `PDF-Signer-<version>-windows-x64-setup.exe` (per user, no
admin rights, no Python) and a user on a Mac drags `PDF Signer.app` out of
`PDF-Signer-<version>-macos-arm64.dmg`. Both can then pick PDF Signer in "Open with" for
`.pdf`, `.docx`, `.doc`, `.odt`, `.rtf`, and a double-click on those files
(after "Open with") opens them in the app. PDF Signer never becomes the default app.
CI builds both on pull requests and on `main`, starts each built app on its runner, opens
a sample PDF, takes a screenshot, quits cleanly, and uploads installer and screenshots.
App behaviour does not change on any system.

## Out of scope

- Linux: nothing changes (`install.sh`, `packaging/pdf-signer.desktop.in`, `.svg`, CI job
  `linux` stay). The Linux CI job only runs the new unit tests. Stated explicitly: the
  current Linux setup does not need to change for this task.
- Code signing, notarization, secrets, releases, tags, auto-update, uploads outside CI artifacts.
- Intel Macs, Windows on ARM, 32-bit Windows, MSI/winget/Store/Homebrew packages.
- Bundling LibreOffice, Word or Pages (found at run time as today).
- Any change in `pdf_signer/` (no `sys.frozen` branches; see "Frozen resources").
- Taking over the default app. No `HKLM`, no `UserChoice`, no `LSHandlerRank` above Alternate.

## Decisions

| Topic | Decision | Why |
|---|---|---|
| Freezer | **PyInstaller**, `--onedir` (not onefile), `--windowed`, no UPX | One tool for both OS, mature Qt/PySide6 hooks, native arm64. onedir starts faster, needs no temp unpack, is less often flagged by antivirus, and keeps the Qt LGPL libraries as separate replaceable files. Rejected: Briefcase (extra layer over a packager plus its own installer tools, more new tools), Nuitka (needs a C toolchain, slow CI, weaker 3.14 evidence). |
| Windows installer | **Inno Setup 6** (`ISCC.exe`), installed on the runner with `choco install innosetup --version <pin>` (as LibreOffice already is) | Per-user install, Start menu, uninstaller, registry keys and two languages are declarative. Rejected: WiX (MSI, needs more tooling), NSIS (scripting style, no gain). |
| macOS image | `hdiutil create -format UDZO` and `codesign --sign -` (both ship with macOS) | No new tool. |
| Icons | Built at build time from `packaging/pdf-signer.svg`: Qt `QSvgRenderer` renders PNGs, Pillow (already a dependency) writes `.ico` and `.icns` | No binary icons in the repo, no `iconutil`, no ImageMagick. |
| New Python dependency | one optional extra `build = ["pyinstaller==<pin>", "pyinstaller-hooks-contrib==<pin>"]` in `pyproject.toml`; not in `dependencies`, not in the wheel | Build-only, pinned. |

Licences (all are build tools; none is linked into the app's Python code):
- PyInstaller: GPL-2.0-or-later **with a bootloader exception** that lets the frozen output
  carry any licence, so an AGPL-3.0 app is fine. `pyinstaller-hooks-contrib`: GPL-2.0-or-later
  (hooks) / Apache-2.0 (runtime hooks). Its dependencies altgraph, macholib, pefile are MIT.
  The developer copies the exact licence names from the installed metadata into `THIRD_PARTY.md`.
- Inno Setup: the Inno Setup licence (free, also for commercial use, the setup loader may be
  redistributed). The installer is a separate program that unpacks the app: aggregation, not
  a combined work. Listed in `THIRD_PARTY.md` as "build tool, not part of the app".
- The built app contains Qt (LGPL-3.0), PyMuPDF (AGPL-3.0), pillow-heif libs (LGPL/GPL).
  Both packages ship `LICENSE` and `THIRD_PARTY.md` in the app folder; `docs/install.md` names the
  source repository (AGPL source offer).

**Python 3.14 support.** The round 1 developer checked the PyInstaller, hooks-contrib and Inno Setup
versions and dates (see round 1 notes.md and `pyproject.toml`); no fallback to 3.13 (`requires-python` is `>=3.14,<3.15`).

**Size (estimates, measured in CI).** App folder 150-250 MB, installer/.dmg about 60-100 MB. The
build prints sizes in the step summary and **fails above 450 MB for the app folder** (accidental include).
PySide6 add-ons we do not import (`QtWebEngine*`, `Qt3D*`, `QtQuick*`, `QtMultimedia*`) are excluded with `--exclude-module`.

## Frozen resources, icons and data paths

- Code finds resources with `Path(__file__).resolve().parents[1] / "resources"`
  (`core/fonts.py:14`, `library/hand_fonts.py:13`, `ui/icons.py:18`). PyInstaller places modules
  and data under its bundle folder keeping the package layout, so adding
  `--add-data pdf_signer/resources:pdf_signer/resources` (`;` on Windows) makes the **same**
  expression resolve inside the bundle. **No code change**, no `sys._MEIPASS` and no `sys.frozen` anywhere in
  `pdf_signer/` (a test enforces it).
- Proof: `verify_bundle(app_dir)` in the build scripts fails when `DejaVuSans.ttf`, the 8 handwriting
  font folders, every icon in `ICON_FILES`, `LICENSE` and `THIRD_PARTY.md` are missing under the bundle. The smoke test
  shows the toolbar icons in the screenshot.
- Data and config: `paths.py` uses only `APPDATA`, `Path.home()`, `XDG_*` and never a program
  location, so installed and source runs use the **same** folders: Windows `%APPDATA%\pdf-signer`,
  macOS `~/Library/Application Support/pdf-signer`. The installer and uninstaller never create, move or delete
  them (the signature library lives there). `docs/install.md` says so.
- App icon: Windows `.exe` icon and Start-menu/uninstaller icon from the generated `.ico`; macOS bundle icon
  `CFBundleIconFile` from the generated `.icns`. The Qt window icon is not set today (as on Linux, where the desktop file
  supplies it); the OS takes the exe/bundle icon, so no app code changes.

## Changes

New files only, except where marked. Python files are kept below 300 lines. The folder is named
`packaging/` and is **not a Python package** (no `__init__.py`): the name collides with the PyPI
`packaging` library that pip and pytest import. Tests load these modules with
`importlib.util.spec_from_file_location` through one helper `tests/packaging_modules.py`. Module file
names are unique (`build_windows.py`, `build_macos.py`, not `build.py`) so mypy does not report duplicates.

| File | Content |
|---|---|
| `packaging/doctypes.py` | The single table of document types (below), `BUNDLE_ID`, `APP_NAME = "PDF Signer"`, `EXE_NAME = "pdf-signer"`; `inno_registry_lines() -> list[str]`; `plist_document_types() -> list[dict[str, object]]`; `app_version()` reads `pyproject.toml`. |
| `packaging/icons.py` | `render_pngs(svg, sizes) -> dict[int, bytes]`; `write_ico(pngs, path)`, `write_icns(pngs, path)` (Pillow). |
| `packaging/signing.py` | `signing_requested(env, target) -> bool` and the one marked `sign(target, path)` placeholder (below). |
| `packaging/launcher.py` | 3 lines: `from pdf_signer.app import main; raise SystemExit(main())`, PyInstaller's entry script. |
| `packaging/windows/build_windows.py` | `pyinstaller_argv(...) -> list[str]`, `verify_bundle`, `build()` (runs PyInstaller, writes `associations.iss`, runs `ISCC.exe`), output in `build-out/` (git-ignored). |
| `packaging/windows/pdf-signer.iss` | Inno script (below). `#include "associations.iss"` is generated. |
| `packaging/macos/build_macos.py` | `pyinstaller_argv`, `patch_info_plist(plist_path)`, `verify_bundle`, `adhoc_sign`, `make_dmg`, `build()`. |
| `tests/ci_smoke_built.py` | Smoke test of the built app (below). Reuses `validate_png` and the OS desktop capture of `tests/ci_screenshots.py`; if that makes a file too long, move the shared helpers to `tests/ci_capture.py`. |
| `.github/workflows/package.yml` | The packaging workflow (below). `ci.yml` stays unchanged. |
| `pyproject.toml` (modified) | extra `build`. Nothing else. |
| `.gitignore` (modified) | `build-out/`. |
| `THIRD_PARTY.md`, `docs/install.md` (new), `docs/run-from-source.md`, `docs/architecture.md` row 10b | docs (below). |
| `tests/test_packaging_*.py` | tests (below). |

### Document types (one table, two generators)

| Suffix | Windows MIME/ProgId note | macOS UTI | Role | Rank |
|---|---|---|---|---|
| `.pdf` | | `com.adobe.pdf` | Editor (we save a new file with changes) | Alternate |
| `.docx` | | `org.openxmlformats.wordprocessingml.document` | Viewer (read only, converted to PDF) | Alternate |
| `.doc` | | `com.microsoft.word.doc` | Viewer | Alternate |
| `.odt` | | `org.oasis-open.opendocument.text` | Viewer | Alternate |
| `.rtf` | | `public.rtf` | Viewer | Alternate |

The table is checked against `core/convert` (the set of convertible suffixes) plus `.pdf`, and against the
`MimeType=` line of `packaging/pdf-signer.desktop.in`, so the three platforms cannot drift.

### Windows installer (`pdf-signer.iss`)

- `[Setup]`: fixed `AppId` GUID, `AppName=PDF Signer`, `AppVersion={#AppVersion}` (passed as `/DAppVersion=` from `app_version()`),
  `PrivilegesRequired=lowest`, `PrivilegesRequiredOverridesAllowed=` (empty: never asks for admin),
  `DefaultDirName={autopf}\PDF Signer` (resolves to `%LOCALAPPDATA%\Programs` for a per-user install),
  `ArchitecturesAllowed=x64compatible`, `ArchitecturesInstallIn64BitMode=x64compatible`, `ChangesAssociations=yes`,
  `SetupIconFile`, `UninstallDisplayIcon`, `Compression=lzma2`, `OutputBaseFilename=PDF-Signer-{#AppVersion}-windows-x64-setup`.
  Uninstaller and "Apps & features" entry come from Inno.
- `[Languages]` english and russian (`compiler:Languages\Russian.isl`); `[CustomMessages]` hold every text we add
  (task names, run-after-install), both languages (a test checks key parity).
- `[Icons]`: Start-menu entry `{autoprograms}\PDF Signer`; optional desktop icon task, unchecked.
- `[Files]`: the PyInstaller onedir folder, recursive. `[Run]`: launch after install, `skipifsilent`.
- `[Registry]` (all lines generated by `inno_registry_lines()`; root always `HKCU`):
  - `Software\Classes\PDFSigner.Document` (ProgId): `FriendlyTypeName`, `DefaultIcon`, `shell\open\command` = `"{app}\pdf-signer.exe" "%1"`; flag `uninsdeletekey`.
  - `Software\Classes\Applications\pdf-signer.exe`: `shell\open\command` as above, `SupportedTypes` with one empty value per suffix; `uninsdeletekey`.
  - For each suffix: `Software\Classes\<suffix>\OpenWithProgids`, value name `PDFSigner.Document`, type `none`, flag `uninsdeletevalue`. This is the standard "Open with" list entry.
  - **Never** written: the default value of `Software\Classes\.pdf` (or of any suffix key), `FileExts\...\UserChoice`, `RegisteredApplications`, any `HKLM`.
- Argument handling needs no code: Explorer passes the path in `argv[1]`, which `app.first_file_argument` already uses.

### macOS bundle

- PyInstaller (`--windowed --name "PDF Signer" --icon <icns> --osx-bundle-identifier <BUNDLE_ID>`, native arm64 on `macos-15`; `argv_emulation` stays **off** because Qt receives the Apple Event itself) creates `PDF Signer.app`.
- `patch_info_plist(path)` (plistlib, **idempotent**: sets keys, replaces, never appends) adds `CFBundleDocumentTypes` from
  `plist_document_types()` (`CFBundleTypeName`, `CFBundleTypeRole`, `LSItemContentTypes`, `CFBundleTypeExtensions`,
  `LSHandlerRank = "Alternate"`), `CFBundleShortVersionString`/`CFBundleVersion` from `app_version()`, `LSMinimumSystemVersion = "13.0"`,
  `NSHighResolutionCapable = true`, `NSAppleEventsUsageDescription` (English text: PDF Signer asks Word or Pages to
  convert a document to PDF; only in English for now, see Risks).
- After the plist change the signature is invalid, so `adhoc_sign` runs `codesign --force --deep --sign - "PDF Signer.app"`
  (Apple Silicon refuses to run unsigned arm64 code; ad-hoc is not a Developer ID signature), then `codesign --verify`.
- `make_dmg`: staging folder with the `.app` and a symlink `Applications`, `hdiutil create -volname "PDF Signer" -srcfolder <staging> -ov -format UDZO <dmg>`.
  `lipo -archs` of the main executable must equal `arm64` (build fails otherwise).
- Qt file-open event: `FileOpenFilter` (task 10) is installed before the window exists and queues early events: nothing to add.

### Signing hook (kept easy to add) — see A1 for the binding rule

`signing.py` defines `REQUIRED` (names only) and `signing_requested(env, target)`: true only when **all** names are present and non-blank.
It is an inert hook: `python packaging/signing.py <target> <path>` prints `signing skipped: no certificate configured` and exits 0 when
not requested; `sign()` fails loudly if reached. No workflow binds any secret (A1). Secrets are never echoed or written to files in the repo.

## Round 2 amendments (security review of round 1)

Four findings, fixed in the developer's round 2 (CI-driven rounds follow).
**A1. No secret bindings in any workflow (high; user decision "unsigned for now", 2026-11-30).**
- No file in `.github/workflows/` contains `secrets.` or a `secrets:` key. The job-level `env:`
  with the five certificate names is removed from `package.yml`. Build, pip and smoke steps
  and PR code can never see a secret.
- The `Sign (skipped without secrets)` step stays as an inert hook: no `env:` secrets, no `if:`
  on secrets; it runs `python packaging/signing.py <target> <path>`, which, with the
  environment as it is, prints `signing skipped: no certificate configured` and exits 0.
  `signing_requested` / `sign()` stay as they are (`sign()` fails loudly if reached).
- Future step (documented in a comment and in `docs/install.md`, NOT implemented): when the
  user approves signing, it is a separate job on reviewed `main` only, with a protected
  `environment` (required reviewers) and a fresh runner, that downloads the unsigned artifact
  as data and holds the secrets only for the signing command.
- Tests: no workflow file contains `secrets.`; no `secrets:` key; `signing.py` run as a
  subprocess with an empty env exits 0 and prints "skipped"; `sign()` raises.

**A2. Provenance in install instructions (medium).** `docs/install.md` sends users only to the canonical
repository and a successful `main` run; PR artifacts are for reviewers. Test: it mentions "main" and never says to install from PR runs.

**A3. Windows "Share via desktop mail" in the frozen app (medium, regression).**
`pdf_signer/core/share/windows_mail.py:118` starts
`[sys.executable, "-I", "-m", "pdf_signer.core.share.windows_mapi", path]`. In the build
`sys.executable` is `pdf-signer.exe`, so the launcher would open it as a document. Fix **without
touching `pdf_signer/`** (the rule stays): `packaging/launcher.py` checks
`sys.argv[1:4] == ["-I", "-m", "pdf_signer.core.share.windows_mapi"]` **before** importing the
app and then runs `runpy.run_module("pdf_signer.core.share.windows_mapi", run_name="__main__",
alter_sys=True)` with `sys.argv = ["windows_mapi", *sys.argv[4:]]` and exits with its result.
Only that one module name is accepted (allow-list; any other `-m` value is treated as a normal
argument as today). `build_windows.py` adds `--hidden-import pdf_signer.core.share.windows_mapi`
(plus any module it imports that PyInstaller cannot see). The helper still runs in a separate
process, without system Python. The launcher stays under 300 lines and the 3-line description
above becomes "about 15 lines". Tests: the launcher dispatch function (put the logic in a
function `mapi_helper_args(argv) -> list[str] | None` so it is unit-testable) returns the tail for
the exact allow-listed form and `None` for other forms, including `-m other.module`; the
Windows argv contains the hidden import; the Windows smoke test runs
`pdf-signer.exe -I -m pdf_signer.core.share.windows_mapi` with no path and expects the helper's
own failure exit (no new window) within 20 s. Residual: the real compose window is a live check on Windows.

**A4. Build dependency graph pinned (medium).** Two direct pins are not enough. Add
`packaging/constraints-windows.txt` and `packaging/constraints-macos.txt`: exact `==` pins of
**every** package that `pip install -e ".[build]"` brings on that OS, including PyInstaller's
dependencies (altgraph, packaging, setuptools, pefile and pywin32-ctypes on Windows, macholib
on macOS, and any other the pinned version declares) and the existing runtime pins.
Developer generates them from the pinned packages' PyPI metadata (no Windows or Mac here);
`package.yml` installs with `pip install -c packaging/constraints-<os>.txt -e ".[build]"`
and `python packaging/check_pins.py packaging/constraints-<os>.txt` **fails the job** if
`pip freeze --exclude-editable` differs from the file. `THIRD_PARTY.md` lists
the licence of each build-only package, including pywin32-ctypes (BSD-3-Clause, to be
confirmed from its metadata). Tests: every non-comment line of both files is `name==version`;
`pyinstaller` and `pyinstaller-hooks-contrib` versions equal the extra's; the workflow uses
`-c` with the file; `check_pins.py` function `diff_pins(frozen, wanted)` unit tested (equal,
missing, extra, name normalisation `_`/`-`/case). No hashes (accepted: a compromised PyPI
release of a pinned version is out of reach of this task).

## Behaviour on failure

- Any build step fails: the job fails (no `continue-on-error`); `build-out/` is removed at the start of every build, so a second
  run (or a rerun after a crash) gives the same result as the first.
- `verify_bundle` missing resource, wrong architecture, size over 450 MB, `ISCC` missing: non-zero exit with the file name; no partial artifact is uploaded as success (upload only after the smoke test; screenshots `if: always()`).
- Installer on a machine where the app runs: Inno closes/updates in place; a second install over the first keeps one set of registry keys (same `AppId`, `OpenWithProgids` value written once).
- Uninstall removes our ProgId, Applications key, `OpenWithProgids` values, the folder and the Start-menu entry; user data is untouched.
- Windowed Windows exe has no console, `sys.stdout` may be `None`: the app writes nothing to stdout (rule T20 forbids print); the smoke test proves a clean start.
- Smoke test timeouts: window/open evidence 30 s, exit 20 s; on timeout the process is killed and the test fails with the reason. A crash message (`Traceback`) on stderr fails it.

## Smoke test (`tests/ci_smoke_built.py --app <exe or .app> --out shots-built --expect-platform windows|cocoa`)

1. Isolated profile (temp `HOME`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`), sample PDF with a Cyrillic and a Latin line (as `ci_screenshots._sample`).
2. Start the **built** executable with the sample path as `argv[1]` (Windows: `pdf-signer.exe`; macOS: `Contents/MacOS/pdf-signer`).
   Real desktop, not offscreen: the screenshot needs it.
3. Evidence that the PDF opened within 30 s: Windows, the process main window title contains `sample.pdf` (PowerShell `Get-Process`); both OS, the `recent_files` entry in `settings.json` under the isolated data path.
   (The developer checks which of these is written when a document opens and uses what works; both OS must have at least one real evidence, not just "still running".)
4. Screenshot of the desktop (existing OS tools: PowerShell `CopyFromScreen`, `screencapture -x`) to `built-<os>-main.png`, checked with `validate_png`.
5. Clean exit: Windows `CloseMainWindow()` via PowerShell; macOS `NSRunningApplication.terminate()` through PyObjC (already installed on the runner as a runtime dependency; no Apple Events/TCC prompt). Exit code must be 0 within 20 s.
6. **Windows only, additional job steps**: before the app starts, run `setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER /LOG=<file>` and smoke-test the **installed** `pdf-signer.exe`; assert (Python `winreg`) the five `OpenWithProgids` values exist and the **default value of `HKCU\Software\Classes\.pdf` is unchanged** from before the install; run `unins000.exe /VERYSILENT`; assert folder and keys are gone and the `%APPDATA%` test folder survives.
7. **macOS only**: mount the `.dmg` (`hdiutil attach -nobrowse -readonly`), copy `PDF Signer.app` to a temp folder like a user would, detach, run `plutil -lint` on `Info.plist`, run steps 1-5 on the copy, then one more start through LaunchServices, `open -a "<copy>" sample.pdf`, to exercise the real Apple Event into `QFileOpenEvent` (runner home is disposable; evidence is `recent_files` there). If this second start proves flaky on the runner the developer keeps it out of the gate, says so in notes.md, and leaves it as a live check.

## CI (`.github/workflows/package.yml`)

- Triggers, `permissions: contents: read`, `concurrency` and `defaults.run.shell: bash` exactly as `ci.yml`. Jobs `Package (windows)` on `windows-2025`, `Package (macos-arm)` on `macos-15`, timeout 40 min, `fail-fast: false`.
- Steps: checkout (`persist-credentials: false`), setup-python 3.14, pip install (A4), (Windows) `choco install innosetup`, build, inert signing hook (A1), smoke test, size summary, uploads.
- Actions: only `actions/checkout`, `actions/setup-python`, `actions/upload-artifact`, **pinned to the same SHAs as in `ci.yml`**.
- Artifacts, 14 days: `windows-installer` (the `*-setup.exe`), `macos-dmg` (the `.dmg`), `screenshots-built-windows`, `screenshots-built-macos-arm` (`if: always()`), plus the Inno log.
- No release, no tag, no upload other than `upload-artifact`.

## Docs

- `docs/install.md` (English): install from the artifact zip; first start of an unsigned app (SmartScreen "More info" → "Run anyway"; macOS right-click → Open, or
  Privacy & Security → "Open Anyway"); "Open with"; making it the default yourself; uninstall; data folders (kept on uninstall); AGPL source link; no Python needed;
  Word, Pages, LibreOffice not included; the future signing step (A1).
- `docs/run-from-source.md` links to it. `docs/architecture.md` row 10b: file list and "done".

## Tests (Linux gate, pure unit tests; the tester adds none that need Windows or macOS)

1. `doctypes`: suffix set equals `{".pdf"}` plus the converter suffixes and the `MimeType=` suffixes of `pdf-signer.desktop.in`; roles: only `.pdf` is Editor, the others Viewer.
2. **Not default** (Windows): every generated registry line has root `HKCU`; none targets the default value of a suffix key, none contains `UserChoice`, `RegisteredApplications` or `HKLM`; each `OpenWithProgids` line has `uninsdeletevalue`, each ProgId/Applications line `uninsdeletekey`. The `.iss` has `PrivilegesRequired=lowest`, no `admin`, x64 settings, one `AppId`.
3. **Not default** (macOS): every document type has `LSHandlerRank == "Alternate"`; no `Owner`/`Default` anywhere; the role is one of Editor/Viewer; `patch_info_plist` applied twice equals applied once (temp plist); version, minimum system, document type count 5.
4. `.iss` `[CustomMessages]`: every key has an `en` and a `ru` line; `[Languages]` has both.
5. `signing_requested`: false for no variables, for some, for blank values; true for all; no workflow file contains `secrets.` (A1); `signing.py` skips with exit 0 without secrets; `sign()` raises when called.
6. Workflow text checks (no PyYAML): every `uses:` is `actions/...@<40 hex>`; the SHAs equal those in `ci.yml`; `permissions` is `contents: read`; same triggers as `ci.yml`; uploads named as listed; no `release`/`tag`/`gh ` publishing commands.
7. `pyinstaller_argv` (both OS): has `--onedir`, `--windowed`, `--noconfirm`, `--clean`, the resources `--add-data`; has no `--onefile`, no `--upx-dir`; paths with spaces stay single elements. `build()` removes `build-out/` first (temp dir).
8. `verify_bundle` with a fake tree: passes when complete, names the missing file when not; size limit; `lipo` result parsing (`arm64` ok, `x86_64 arm64` rejected).
9. `icons`: `render_pngs` returns the requested sizes with non-blank pixels; `write_ico` and `write_icns` files reopen with Pillow and contain the sizes.
10. `pyproject`: `build` extra pins exactly (`==`) and is not in `dependencies`; the wheel test (`test_wheel_contains_bundled_icons`) still passes.
11. **No behaviour change**: no `_MEIPASS`/`frozen` text in `pdf_signer/`; with `sys.frozen=True` and `sys._MEIPASS` monkeypatched, `config_dir()`, `data_dir()` and `ICON_DIR` equal their normal values; `git diff` of `pdf_signer/` is empty (the tester checks).
12. Gate: ruff and mypy (3 platforms) pass on the new Python files; each file ≤ 300 lines; `.iss`/workflow files too.

### What CI proves, and what stays for the user's live checks

| Proven by a green CI run | Only the user can check (Mac expected 2026-12-07, Windows later) |
|---|---|
| The unit tests above, on three systems; the gate | Double-click a PDF in Finder/Explorer after "Open with" → the PDF Signer window opens that file |
| The built app starts on a real Windows and macOS (arm64) desktop, finds fonts, icons and Qt plugins, opens a PDF, screenshot, exits with code 0 | Gatekeeper and SmartScreen prompts and the steps in `docs/install.md` as written |
| The Windows installer installs silently without admin, the app starts from the installed folder, the five `OpenWithProgids` values exist, the `.pdf` default is unchanged, the uninstaller removes everything | The look of the Explorer "Open with" list and Windows 11 "Choose another app"; the uninstall from Settings → Apps; Start-menu entry and icon |
| The `.dmg` mounts, the copied `.app` passes `plutil`, `codesign --verify`, `lipo` (arm64), and starts; (if kept) the Apple Event opens a file | Finder "Open With" list, icon, the Dock drop, Word/Pages permission prompts from the packaged app (`NSAppleEventsUsageDescription`) |
| Sizes and artifact upload | Quarantined download from a browser; behaviour on Windows 10 vs 11, on a Mac with another macOS version |

## Risks

- **Python 3.14 + PyInstaller is unverified here** (see Decisions): Step 1 gate.
- **Hidden imports/plugins**: PySide6 plugins (`platforms`, `imageformats`, `iconengines` for SVG), PyMuPDF and pillow-heif native libs may need `--collect-all`/`--hidden-import`; the smoke test is the check. Expect the first CI run to need a fix round.
- **Windowed exe has no console** (`stdout` is `None`): a crash is silent for the user. Accepted.
- **Antivirus/SmartScreen** may flag an unsigned exe; documented in `docs/install.md`.
- **macOS ad-hoc signature** changes with every build, so Automation permissions may be asked again after an update. Accepted.
- **`NSAppleEventsUsageDescription` is English only**; app UI strings are not touched.
- **`BUNDLE_ID`** (`app.pdfsigner.PDFSigner`) is a placeholder; changing it later makes macOS treat it as another app.
- Whiteout stays a visual cover, not redaction; unchanged. Rare races caused by the user's own action (uninstalling or updating while the app is open, opening the same file from Explorer twice at once) are documented residual risks.
- `choco` and Inno Setup are downloaded on every run: pinned by version, not by hash. Accepted; as LibreOffice today.
- `hdiutil detach` may fail on a busy runner; the build retries once with `-force`.

## Ask first (developer stops with `needs_human`)

- Any dependency or tool beyond: PyInstaller, pyinstaller-hooks-contrib (pinned, extra `build`), Inno Setup (choco, pinned).
- Python 3.14 not supported by the candidate PyInstaller (Step 1).
- Any edit in `pdf_signer/`, any `sys.frozen` branch, any change of data/config paths or settings fields.
- Any real signing code, any secret, tag, release or non-`actions/` action; changing `ci.yml` triggers.
- Registering for more suffixes, `HKLM`, default-app claims, or `LSHandlerRank` other than `Alternate`.

## Steps (one developer round)

Round 1 built steps 1-8 (gate on tool versions; `build` extra, `.gitignore`, `THIRD_PARTY.md`; doctypes, icons, signing,
launcher; Windows build and `.iss`; macOS build; smoke test; workflow; docs) with tests 1-12. Round 2 (one small change): A1-A4 above,
then the full suite and the gate on Linux; notes.md lists what ran locally and what only CI can show.
