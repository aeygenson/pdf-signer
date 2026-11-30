# task-011 (plan item 10a-5): "Open with", shortcuts, CI on three systems with window screenshots

Source of truth: `docs/design/task-010.md` (approved), sections E, G, H, Tests 9-10, "What CI proves". This file
adds only what is new or more exact for this task. Where the two differ, this file wins (the differences are
listed under "Changes to task-010 section G").


> Update (user, 2026-11-30): macOS is Apple Silicon only. PyMuPDF 2.2 has no macOS x86_64 wheel, so the `macos-intel` job and Intel support are dropped.

## Goal

The program opens a document passed by the OS ("Open with" on Windows via argv, a macOS file-open event) and the
keyboard shortcuts follow each system's standard (Cmd on macOS), with Linux unchanged. A GitHub Actions workflow
runs the whole test suite, the ruff/mypy gate and a real LibreOffice conversion on Ubuntu, Windows, macOS (Apple
Silicon) and macOS (Intel), and on Windows and macOS takes light and dark screenshots of the real window and desktop
as downloadable artifacts. The user has no Windows or Mac, so these are the only real-OS evidence.

## Out of scope

- Steps 4-6 of task-010 (Word/Pages, Windows share, macOS share), PyObjC, installers/file association (10b).
- Running Word, Pages, mail clients, Telegram in CI. Anything published, secrets, non-first-party actions.
- Any new runtime or dev dependency (no `pytest-timeout`, no `pytest-xdist`). Redaction topics.
- Restructuring merged code. Edits to existing modules are limited to the ones named below.

## Changes

### 1. `app.py`: `create_window`, argv rule (task-010 E)

```python
def create_window(app: QApplication, settings: Settings) -> MainWindow:
    """Apply language and theme, build and show the main window."""
def main() -> int: ...
```

- `create_window` holds the current body of `main()` from `settings.language` handling through `window.show()` and the
  first-run `save_settings()`. It does **not** touch `sys.argv` and does not call `app.exec()`.
- `main()`: `app = QApplication(sys.argv[:1])`, application name/desktop file name as today, `settings = Settings.load()`,
  `open_filter = FileOpenFilter(app)`, `app.installEventFilter(open_filter)` (**before** `create_window`),
  `window = create_window(app, settings)`, `open_filter.attach(window)`, then the argv rule, then `app.exec()`.
- Argv rule: the first item of `sys.argv[1:]` that does not start with `-` is opened with
  `QTimer.singleShot(0, lambda: window.open_pdf(Path(item)))` (today: always `argv[1]`; a leading option no longer
  becomes a file name). No other argument parsing.
- Linux behaviour is identical for `prog file.pdf`.

### 2. `ui/open_events.py` (new, <= 80 lines)

```python
class FileOpenFilter(QObject):
    def __init__(self, parent: QObject | None = None) -> None: ...
    def attach(self, window: MainWindow) -> None: ...   # flush queued paths, then open directly
    def eventFilter(self, watched: QObject, event: QEvent) -> bool: ...
```

- `eventFilter`: only `event.type() == QEvent.Type.FileOpen` is handled; everything else returns `False` at once.
  Cast to `QFileOpenEvent`; `file = event.file()`. Empty string (URL-only event) → return `True`, nothing else.
- `path = Path(file)`. Accept if `path.suffix.lower() == ".pdf"` or `is_convertible(path)` (same two checks as
  `viewer_actions.py:100`, no new type list). Not accepted → `_open_error("error.invalid")` on the window (queued as an
  "invalid" marker if no window yet, shown by `attach`). The check is by suffix only; the existing open path already
  validates content.
- Window not ready → append to a list (cap 8 entries; extra ones dropped). `attach` sets the window, then for each queued
  path schedules `QTimer.singleShot(0, ...)`.
- Window ready → `QTimer.singleShot(0, lambda: window.open_pdf(path))` so the handler never runs a modal dialog inside the
  event filter. `open_pdf` already returns `False` when a conversion is running or the user refuses to discard changes:
  a second event while busy is therefore ignored, not a crash. The event is always consumed (`True`).
- No logging of the path (PY-LOG-3); at most `log.debug("file open event suffix=%s", suffix)`.
- Installed on every OS; on Linux/Windows the event never arrives.
- Use `QTimer.singleShot(0, window, callable)` (context object) or a lambda that checks the window still exists
  is not required: the filter lives as long as the app.

### 3. `ui/shortcuts.py` (new, <= 70 lines)

```python
def sequences(key: str, literals: tuple[str, ...]) -> list[QKeySequence]: ...
```

Table `_STANDARD: Final[dict[str, QKeySequence.StandardKey]]` exactly as task-010 E: `open`→Open, `quit`→Quit,
`save`→Save, `save.as`→SaveAs, `undo`→Undo, `redo`→Redo, `find`→Find, `find_next`→FindNext,
`find_previous`→FindPrevious, `zoom_in`→ZoomIn, `zoom_out`→ZoomOut. **The developer must check each key against the
`self._action("…")` calls in `ui/main_window.py` / `ui/editing.py` / `ui/viewer_actions.py` and name every unmapped or
differently named action in notes.md** (a key that does not exist in the table simply uses its literals).
Result = `QKeySequence.keyBindings(std)` followed by `QKeySequence(literal)` for each literal, de-duplicated by
`toString(PortableText)`, standard first, order otherwise stable. Empty `literals` and no standard → `[]`.
A literal that Qt parses to an empty sequence is dropped.
`MainWindow._action` changes by exactly one line (`action.setShortcuts(sequences(key, shortcuts))`); the
`QKeySequence` import there is dropped if it becomes unused (gate).
On Linux every current shortcut stays (literals kept), standard bindings only add.

### 4. LibreOffice ZIP preflight bound (security follow-up)

Problem: `convert_archive.is_writer_archive` calls `ZipFile(source)` on a user file with no bound on size, entry count
or central-directory length; `word_guard` already has `_bounded_directory`.

- New `pdf_signer/core/zip_bounds.py` (<= 90 lines) with the logic **moved** from `core/office/word_guard.py`
  (`_ZIP_END`, `_ZIP_END_MAGIC`, `_CENTRAL_HEADER_SIZE`, `_MEMBER_LENGTHS`, `_directory_entries_fit`, `_bounded_directory`):

  ```python
  def bounded_directory(stream: BinaryIO, *, size_limit: int, entry_limit: int, directory_limit: int) -> bool: ...
  ```
  Same checks as today (size >= end record and <= `size_limit`; no multi-disk; `count <= entry_limit`;
  `length <= directory_limit`; `offset + length == end`; comment length consistent; no ZIP64 locator; every header
  walked and `PK\x01\x02`).
- `word_guard.py` calls it with its own `_PACKAGE_LIMIT`, `_ENTRY_LIMIT`, `_DIRECTORY_LIMIT`; behaviour and its tests
  unchanged (`word_guard` stays below its current size).
- `convert_archive.is_writer_archive`: open the file with `source.open("rb")`, call
  `bounded_directory(stream, size_limit=64 MiB, entry_limit=2048, directory_limit=2 MiB)`; `False` → return `False`
  (not a Writer archive → the caller reports `convert.failed`, no process starts). Then `ZipFile(stream)`. Add `OSError`
  to the caught exceptions. Named constants in `convert_archive.py`. Documents bigger than 64 MiB as `.docx/.odt` are
  therefore refused (same bound as the Word guard; stated in notes and in docs/design.md 3.8).
- Also in `_has_word_main_part` the `archive.namelist()` is now bounded by the entry limit.

### 5. Runner comment/doc (security follow-up)

No code change. Fix the out-of-date statements:
- `docs/design/task-010.md` section B / table / Risks text that still says taskkill "fallback", "belt and braces" or
  "no taskkill-only fallback" ambiguity is checked against `core/share/runner.py:56-111` and rewritten to: *Windows:
  helper is created `CREATE_SUSPENDED`, assigned to a kill-on-close job, then resumed; if the job cannot be created
  or assigned the helper is killed without ever running; kill = `TerminateJobObject`, then `process.kill()`, then
  `wait(5)`; no `taskkill` is used.* (The architect does this edit in this round.)
- Developer: grep `pdf_signer/` and `tests/` for comments/docstrings that mention `taskkill`, "after launch" or
  "fallback" for the Windows runner; fix any found (docstring of `run_tree` gets one sentence on suspended launch +
  job). If none, say so in notes.

### 6. Tests (task-010 Tests 9, 10; H)

Files (each <= 300 lines):
- `tests/test_open_events.py` (Test 9): uses `QFileOpenEvent` sent with `QApplication.sendEvent` to the filter or the app;
  see Tests.
- `tests/test_shortcuts.py` (Test 10).
- `tests/test_app_create_window.py`: `create_window(QApplication.instance(), settings)` returns a shown `MainWindow` and
  does not read `sys.argv`; argv rule tested through a small pure helper `first_file_argument(argv: list[str]) -> Path | None`
  in `app.py` (added: `["prog"]` → None, `["prog","-x","a.pdf"]` → `a.pdf`, `["prog","--","a.pdf"]` → `a.pdf`? **No**: `--`
  is an option and is skipped like any other argument starting with `-`; so `["prog","--","a.pdf"]` → `a.pdf`).
- `tests/test_zip_bounds.py` and additions to `tests/test_convert_archive.py` (ZIP bound).
- `tests/test_real_desktop.py` (marker `real_desktop`, all OS where the variable is set), `tests/test_real_windows.py`
  (`windows_only`), `tests/test_real_macos.py` (`macos_only`); `tests/test_real_libreoffice.py` is the presence check
  and conversion test (see CI).
- `tests/ci_screenshots.py` (not a test file; named without `test_`) plus `tests/test_ci_screenshots.py`
  that runs it on Linux offscreen (see Tests).

### 7. CI: `.github/workflows/ci.yml`

Changes to task-010 section G (all from the task text):
- Triggers: `pull_request`, `push` to `main` and to `harness/**`, `workflow_dispatch`. (`pull_request` + `push harness/**`
  gives double runs for harness branches with a PR; accepted, `concurrency` cancels the older run of the same ref.)
- Python 3.14 via `actions/setup-python` (pip cache on `pyproject.toml`).
- `permissions: contents: read`; no secrets; no `GITHUB_TOKEN` use beyond default; nothing published.
- Actions: `actions/checkout`, `actions/setup-python`, `actions/upload-artifact`, **pinned**. Pin to a full commit SHA
  only if the developer knows it with certainty (a wrong SHA fails the run at once); otherwise pin to a major tag
  (`@v5`, `@v5`, `@v4`: use the highest major the developer knows exists) and say in notes which. The orchestrator
  reports the CI error if a tag does not exist.
- `defaults.run.shell`: `bash` on all runners (Git Bash on Windows) so one script serves all; PowerShell only where
  needed (screenshot desktop capture is inside the Python script, not the workflow).
- `fail-fast: false`; `timeout-minutes: 30` on the job; `timeout-minutes` on every long step (install 10, tests 15,
  screenshots 5) so a hang names its step.

Matrix `include` (`id`, `os`, `shot`): `linux`/`ubuntu-24.04`/no, `windows`/`windows-2025`/`windows`,
`macos-arm`/`macos-15`/`cocoa`, `macos-intel`/`macos-15-intel`/`cocoa`.

Steps, each with its own `name:` (the failing step name is the first thing the orchestrator reads):
1. `Checkout`.
2. `Set up Python 3.14`.
3. `Install LibreOffice (Linux)` `if: runner.os == 'Linux'`: `sudo apt-get update && sudo apt-get install -y
   libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1 libreoffice-writer`.
   `Install LibreOffice (Windows)`: `choco install libreoffice-fresh -y --no-progress`.
   `Install LibreOffice (macOS)`: `brew install --cask libreoffice`.
   Install failures stay failures (no `|| true`).
4. `Install the project`: `python -m pip install -e ".[dev]"`, then `python -m pip list` (versions in the log).
5. `Check LibreOffice is present`: `PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q
   tests/test_real_libreoffice.py::test_libreoffice_is_found`. Fails the job with a clear name when LibreOffice is missing.
6. `Gate (ruff and mypy)`: `python -m pytest -q -ra tests/test_code_quality.py`. Names the gate when it fails.
7. `Full test suite`: `python -m pytest -q -ra --durations=10 -o faulthandler_timeout=300
   --junitxml=reports/junit-${{ matrix.id }}.xml` with env `PDF_SIGNER_REQUIRE_LIBREOFFICE=1`. (On Windows/macOS the
   offscreen default of `conftest.py` applies here: `PDF_SIGNER_REAL_DESKTOP` is unset.) `-ra` lists every failed/skipped
   test with its reason at the end of the log; failing tests are named by pytest node id.
8. `Real desktop tests` `if: matrix.shot != ''`... runs on Windows and macOS only: env `PDF_SIGNER_REAL_DESKTOP=1`
   `PDF_SIGNER_REQUIRE_LIBREOFFICE=1`: `python -m pytest -q -ra -m real_desktop --junitxml=reports/junit-real-${{ matrix.id }}.xml`.
   If it selects zero tests, pytest exit code 5 fails the step: intended.
9. `Screenshots` same condition: `python tests/ci_screenshots.py --out shots --expect-platform ${{ matrix.shot }}`.
   No `continue-on-error` anywhere.
10. `Upload screenshots` `if: always() && matrix.shot != ''`: `actions/upload-artifact` name `screenshots-${{ matrix.id }}`,
    path `shots/`, `retention-days: 14`, `if-no-files-found: warn`.
11. `Upload test reports` `if: always()`: name `reports-${{ matrix.id }}`, path `reports/`, `retention-days: 14`.

The Linux job runs steps 1-7, 11. `faulthandler_timeout` prints stacks of hanging tests on all OS.
No `PYTHONUTF8` tricks: if Windows console encoding breaks a test, that is a defect to fix, not to hide.

### 8. `tests/ci_screenshots.py` (<= 250 lines; if more, split `tests/ci_shots_capture.py`)

CLI: `python tests/ci_screenshots.py --out DIR --expect-platform windows|cocoa|offscreen`. Written for the gate (no
`print`: use `sys.stderr.write`; typed; docstrings). Exit 0 only when everything below succeeded.

1. Create `DIR`. Temp dir with sample PDF (PyMuPDF, 3 pages, Latin + Cyrillic text, like `conftest.pdf_factory`) and
   temp `HOME`/`USERPROFILE`/`APPDATA`/`LOCALAPPDATA` set **before** importing `pdf_signer` (so the run never touches the
   runner user's data).
2. Do not set `QT_QPA_PLATFORM` except for `--expect-platform offscreen` (set to `offscreen`). Create `QApplication`;
   if `app.platformName() != expect` → error and exit 2 (message names both).
3. `create_window`, open the sample with `window.open_pdf`; spin the event loop (`QTest.qWait` in 50 ms steps, bounded 20 s)
   until the first page is rendered (use the existing signal/attribute that the main-window tests wait on; developer
   names it) else exit 3 "first page not rendered".
4. For `light` then `dark`: `window.settings.theme = ...; apply_theme(...)`/`window.apply_settings()` (whatever the existing theme test
   uses), process events, then save: `main-<theme>.png` = `window.grab()`; `toolbar-<theme>.png` = `window.toolbar.grab()`;
   `menu-<theme>.png` = File menu: `menu.popup(window.mapToGlobal(...))`, wait until `menu.isVisible()`, `menu.grab()`, `menu.close()`.
   `desktop-<theme>.png`: OS capture, Windows: `powershell.exe` (absolute path from `%SystemRoot%`) with a **constant**
   script using `System.Drawing` `CopyFromScreen` writing to a path passed as an argument/env var; macOS:
   `/usr/sbin/screencapture -x <path>` (absolute). Offscreen: `QScreen.grabWindow(0)`. `window.activateWindow()` and a 500 ms wait before it.
   Commands via `subprocess.run(argv, shell=False, timeout=30, check=True)`.
5. Verify every one of the 8 files: exists, size > 0, PNG signature, opens with `QImage`, width >= 200 for toolbar and menu and
   >= 600 for main and desktop, at least 8 distinct colours (sampled grid of pixels). Main and toolbar of light vs dark must
   differ (compare the window background pixel; catches "theme did not apply"). Any failure → exit 1 with the file name.
6. Menu/dark: also assert `window.palette().window().color().lightness()` is lower in dark than in light.

### 9. Real-OS tests (task-010 H; only what Steps 1-3 and 7 can test)

All use `platform_marks` (`windows_only`, `macos_only`, `needs_libreoffice`). Tests for code that does not exist yet
(Word, share, MAPI, PyObjC) are **not** written (later tasks); the list of deferred ones goes in notes.

- `test_real_desktop.py` (`real_desktop`): `QApplication.platformName()` in `{"windows","cocoa"}`; `create_window` shows a window with
  non-zero size; `QFileOpenEvent` sent to the app (filter installed) opens a sample PDF (macOS-relevant; harmless on Windows);
  a `Ctrl+O`/`Cmd+O` standard binding is present on the open action (`QKeySequence.StandardKey.Open` binding in `action.shortcuts()`).
- `test_real_windows.py` (`windows_only`): `paths` data dir equals `%APPDATA%\pdf-signer` (the isolated one) and a settings
  round-trip works in it; directory junction via `mklink /J` (through `cmd.exe /c` with argv, test-controlled temp paths) as ancestor of
  private storage/save target: code refuses, sentinel file in the target untouched; real job-object kill of a grandchild
  through `run_tree` (a `python -c` child that starts a grandchild and sleeps; after `cancel`, the grandchild pid is gone);
  `run_tree` with `capture=True` returns output.
- `test_real_macos.py` (`macos_only`): same data-path test (`~/Library/Application Support/pdf-signer`); symlink ancestor refusal; `killpg` kill
  of a grandchild via `run_tree`.
- `test_real_libreoffice.py` (all OS; skip or fail by `needs_libreoffice`): `test_libreoffice_is_found` (find_libreoffice not None) and
  `test_real_conversion` for a `.docx` and an `.odt` created in the test with Cyrillic text and names `a b.docx`, `Договор №1.docx`,
  `it's.docx` (copy of the same bytes) → PDF opens with PyMuPDF and contains the text; a cancelled and a timed-out run leave no
  `soffice` process whose command line contains the test workspace (check with `ps`/`wmic`-free means: `psutil` is not allowed, so
  check that `run_tree` returned and the workspace removal succeeded; process listing check only on POSIX via `ps -eo args`; on Windows
  `Get-CimInstance Win32_Process` via a constant script is **not** added here). If the existing `tests/test_convert_libreoffice.py`
  already has a real conversion, extend it instead of duplicating.
- Existing POSIX-assuming tests are not re-listed here: step 1 of task-010 marked them; CI will show leftovers (see Risks).

## Interfaces

`create_window(app, settings) -> MainWindow`, `first_file_argument(argv) -> Path | None` (app.py);
`FileOpenFilter(parent)`, `.attach(window)`, `.eventFilter(...)` (ui/open_events.py); `sequences(key, literals)`
(ui/shortcuts.py); `bounded_directory(stream, *, size_limit, entry_limit, directory_limit) -> bool` (core/zip_bounds.py);
`tests/ci_screenshots.py` CLI. No setting, stored data or public interface changes. No new i18n keys are expected (`error.invalid`
exists); if the developer adds one it needs ru and en and the parity test.

## Behaviour on failure

- Open event with empty file, wrong suffix, missing file, directory: ignored or the usual "cannot open" box; current document stays.
  Event before the window exists: queued (max 8), replayed on `attach`; running twice leaves the same state (open_pdf is the same call).
- `.docx`/`.odt` larger than 64 MiB, more than 2048 entries, central directory over 2 MiB, ZIP64, multi-disk, truncated: `is_writer_archive`
  returns False → `convert.failed`; no LibreOffice process starts.
- CI: missing LibreOffice → step 5 fails by name; wrong Qt platform → `ci_screenshots.py` exit 2; any missing/blank screenshot → exit 1;
  artifacts are uploaded even on failure; step timeouts end hangs.
- The screenshot script never uses the real user profile and deletes its temp dir (the output dir stays).

## Tests

Linux, local (must be green):
1. `test_open_events.py` (Test 9): event before `attach` is queued then opened once after `attach`; `.pdf` and `.docx` events
   open (monkeypatch `window.open_pdf` to record paths; one test with a real sample PDF); `.txt` → `_open_error("error.invalid")` called, `open_pdf` not;
   empty `file()` → ignored, returns True, nothing recorded; ten events before attach → only 8 replayed; second event while
   `open_pdf` returns False (busy) → no exception; a non-FileOpen event returns False and is untouched (e.g. a `QEvent.Type.Show`).
2. `test_shortcuts.py` (Test 10): `sequences("open", ("Ctrl+O",))` contains `Ctrl+O` and every `keyBindings(Open)`; patched
   `keyBindings` returning `[Meta+O]`-style macOS bindings → added once, literal kept; `sequences("redo", ("Ctrl+Y","Ctrl+Shift+Z"))`
   keeps both literals and has no duplicates when a binding equals a literal; unknown key → only literals; both empty → `[]`.
   A table test: every key in `_STANDARD` exists in `window.actions` after `MainWindow` is built (catches a misnamed key); every
   previous shortcut literal still appears in `action.shortcuts()` (snapshot of the literals list from the source, not hard-coded twice:
   build the window once with the old behaviour by comparing to `QKeySequence(literal)` for each literal passed to `_action`
   via a patched `_action` recorder).
3. `test_app_create_window.py`: as in Changes 6.
4. ZIP bound: `test_zip_bounds.py` with crafted ZIPs (entry count over limit, central directory over limit, ZIP64 locator, wrong `offset+length`,
   header truncated, comment length mismatch, size over limit with a sparse/`truncate` file, valid small zip → True);
   `test_convert_archive.py`: a `.docx` whose EOCD claims 3000 entries, and one bigger than the limit (patched `size_limit` constant via
   monkeypatch, not a 64 MiB file) → `is_writer_archive` False and `ZipFile` never constructed (monkeypatch `convert_archive.ZipFile` to raise);
   valid docx and odt still accepted; `word_guard` tests unchanged and green.
5. `test_ci_screenshots.py`: runs `tests/ci_screenshots.py --out tmp --expect-platform offscreen` through `subprocess` (`sys.executable`,
   argv, timeout 120 s) and asserts exit 0 and the 8 files; with `--expect-platform windows` on Linux the exit code is 2 (platform mismatch).
   A second test checks the file validator function with a blank image (one colour) → fails.
6. `tests/test_ci_workflow.py`: parses `.github/workflows/ci.yml` with plain text checks (no YAML dependency; `tomllib` is not for YAML:
   use line checks): contains the four runner labels, `contents: read`, `harness/**`, `workflow_dispatch`, `PDF_SIGNER_REQUIRE_LIBREOFFICE`,
   every `uses:` line starts with `actions/`, no `secrets.`, no `continue-on-error`. Catches accidental edits to the agreed
   constraints.
7. Gate: ruff and mypy x3 platforms clean (existing `test_code_quality`); `test_file_size` (<= 300 lines); i18n parity.
8. Whole suite green: report counts.

Only CI (the orchestrator reports it back): the real-OS tests of Change 9 and `ci_screenshots.py` on Windows/macOS cocoa; the
workflow file itself. The developer cannot run `actionlint`; read the YAML twice (indentation, expressions, quoting of
`${{ }}` and of the `python-version: "3.14"` string).

User check (Linux only): start the program with a PDF argument and with a `.docx` argument (opens/converts as before); File > Open,
Save, Undo, Redo, Find, zoom shortcuts work as before. Windows/macOS: nothing live (no machines); screenshots are shown by the orchestrator.

## What CI proves and what it does not (rewrite in task-010.md after this task)

Replace that section's table and add a line "Status after task 11". After this task CI exists and proves, once green on all four runners:
- Full suite and ruff/mypy gate on 3 OS (both macOS architectures); real LibreOffice conversion (spaces, Cyrillic, apostrophe);
  data paths and private storage on real NTFS/APFS; process-tree kill (job object, `killpg`); real Qt `windows`/`cocoa` platform: window, toolbar, menu, both themes (screenshots);
  synthetic `QFileOpenEvent` opens a document on cocoa; standard key bindings present.
- Not proven: Word, Pages, share (not built yet), real Dock/Finder double-click, system dark theme, HiDPI, Windows 10 vs 11, "Open with" from Explorer (argv rule
  is proven by a unit test only), the look of native title bars outside the OS-level desktop captures.
The architect updates the table now to the "exists after task 11" wording; rows for Word/Pages/share/PyObjC/MAPI stay under "later tasks".

## Risks

- First CI runs on Windows/macOS will likely show POSIX/Windows assumptions in tests (paths in assertions, `\r\n`, file locking of open files on
  Windows, long temp paths, permission bits). Fix test or code per `docs/architecture.md` rules; do not skip a test without a reason in the mark.
  The orchestrator pushes the branch and reports logs; expect extra developer rounds.
- Windows: temp dirs still opened by a Qt/MuPDF handle cannot be deleted; tests must close documents (fixtures) before `tmp_path` cleanup.
- macOS runner: `screencapture` may return a blank/black image without Screen Recording permission. The blank check then fails the job (intended; the
  Qt `window.grab()` files are independent of it). If the OS-level capture cannot work, the developer stops with `needs_human` (task-010 Ask first).
- Windows runner: `CopyFromScreen` needs an interactive desktop; hosted runners have one. Same rule.
- Homebrew cask / chocolatey downloads can fail transiently: a re-run is the answer; no retry loops hide it.
- `macos-15-intel` label availability was checked by the orchestrator; if it is retired the job fails at once.
- Pinned action tags/SHAs cannot be verified offline (see step 7).
- A 64 MiB bound on `.docx/.odt` could refuse a real, very image-heavy document. Same bound already applies to Word; mention in
  docs/design.md 3.8.
- Security checks for the security role: `ci.yml` permissions and actions; no secret or runner path in uploaded artifacts (screenshots contain only the
  sample PDF and the temp-HOME window; the desktop capture may show the runner desktop: acceptable); `FileOpenFilter` does not log paths and cannot be made
  to open a non-document (suffix check then `open_pdf` content checks); `bounded_directory` moves unchanged; no `shell=True` in screenshot script;
  absolute paths for `powershell.exe`/`screencapture`; no user text in the PowerShell constant.

## Ask first (developer stops with `needs_human`)

- Any dependency (runtime or dev) or a change to `pyproject.toml` beyond a pytest marker line.
- Changing the trigger set, adding secrets/permissions, a non-first-party action, publishing anything.
- Making the OS-level screenshot optional, or `continue-on-error`.
- Changing stored data, settings or the `ShareBackend` interface; starting Steps 4-6.

## Steps (one developer round each; each ends green on Linux)

1. **ZIP bound + runner docs**: `core/zip_bounds.py`, `word_guard` uses it, `convert_archive` bound, tests (4), grep for the stale runner comment (5).
2. **Open with + shortcuts**: `create_window`, `first_file_argument`, `ui/open_events.py`, `ui/shortcuts.py`, the one-line `_action` change, tests 1-3,
   docs (`run-from-source.md` shortcut list and the Windows "Open with" line stay accurate).
3. **Screenshot script + real tests**: `tests/ci_screenshots.py`, `test_ci_screenshots.py`, `test_real_*.py`, `test_ci_workflow.py`, conftest markers if needed.
4. **Workflow**: `.github/workflows/ci.yml` (as in Change 7); docs: `docs/run-from-source.md` "CI" section (what runs, where artifacts are, how to read a failure:
   step name, `-ra` summary, junit artifact), `docs/architecture.md` §10/§2, `docs/design.md` 3.8/3.9/8a/10 (10a-5 done), `docs/python-guidelines.md` if a rule
   changes. Notes list what ran locally and what only CI can show.
