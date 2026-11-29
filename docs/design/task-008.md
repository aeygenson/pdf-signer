# task-008 — Open Word / LibreOffice documents by converting to PDF

Source: design.md 3.8, 5, 8a, 9 item 10; architecture.md (cross-platform rule); python-guidelines.md.

## Goal
File → Open, drag-and-drop, "Open with"/argv and Recent accept `.docx .doc .odt .rtf` besides `.pdf`.
The document is converted off the UI thread by an installed LibreOffice (headless, own temporary
profile) behind a cancellable progress dialog. The result opens as a new UNSAVED PDF titled
"from <name>.docx"; Save offers `<name>.pdf` (or `<name>_signed.pdf` after edits) next to the
source; the source is never touched.

## Out of scope
- Windows/macOS converter lookup (task 9: only the seam is built; those platforms return "not found").
- Export PDF → Word (3.10), OCR, converting `.xlsx/.pptx/.ods`, batch conversion.
- Fixing font differences; a "convert only, do not open" command; remembering converted PDFs.
- Snap/flatpak sandbox path problems beyond what is written under Risks.

## Decisions
1. **Copy-in.** The source is copied (read-only open, `shutil.copyfile`) into `<tmp>/in/<same file name>`
   and LibreOffice converts the copy. LibreOffice therefore writes its `.~lock.*#` file in the temp
   dir, never next to the source. Source stays byte-identical; no lock file can remain beside it.
   The argv input is the absolute copy path (starts with `/`, so a name like `-x.docx` cannot be read
   as an option) and keeps the original file name, so spaces/Cyrillic/quotes are real test cases.
2. **Tree kill.** `core/share/runner.py` `run()` cannot cancel or kill a tree, so one new function is
   *added* there (existing `run`/`launch` untouched): the process starts in its own session
   (`start_new_session=True`) and timeout/cancel/finally do `os.killpg(pid, SIGKILL)`, then reap.
   `soffice` is a shell wrapper that starts `soffice.bin`; both are in the group.
3. **Result is bytes.** The converted PDF is read into memory, verified, then the temp dir is deleted.
   The document is opened with `pymupdf.open(stream=…)`; it has `path = None`, hence it is unsaved
   and Save goes to Save As. No temp file lives on after the conversion.
4. **One entry point.** `MainWindow.open_pdf(path)` stays the single door for dialog, drop, argv and
   Recent; it branches on the suffix. For a convertible file it returns `True` when the conversion
   *started* (the document arrives later); a refusal (no converter, another conversion running,
   discard cancelled) returns `False`.

## Changes
| File | Change |
|---|---|
| `pdf_signer/core/converter_find.py` (new) | Find the converter. |
| `pdf_signer/core/convert.py` (new) | Pipeline: copy, argv, run, verify, return bytes. Qt-free. |
| `pdf_signer/core/share/runner.py` | Add `run_tree` + `TreeResult`/`TreeOutcome` (additive, ≤ +45 lines). |
| `pdf_signer/core/document.py` | `converted_from: Path \| None = None`; classmethod `from_converted(data, source)`. |
| `pdf_signer/core/save.py` | `default_save_name(document, suffix="_signed", *, edited=True)`; see Interfaces. |
| `pdf_signer/ui/convert_actions.py` (new) | `ConvertActions`: progress dialog, worker, cancel, result/errors. |
| `pdf_signer/ui/convert_worker.py` (new) | `ConvertWorker(QRunnable)` + signals (same pattern as `share_worker.py`). |
| `pdf_signer/ui/main_window.py` | Branch in `open_pdf`; create `self.converting`; open filter. At 289 lines already: if it passes 300, move `choose_pdf` into `viewer_actions.py` (allowed, nothing else is restructured). |
| `pdf_signer/ui/viewer_actions.py` | `open_dropped_pdf`: accept `.pdf` or convertible suffix. |
| `pdf_signer/ui/editing.py` | Title name for unsaved converted document (see Interfaces). |
| `pdf_signer/ui/save_actions.py` | Pass `edited=not window.undo_stack.isClean()`; `source=document.path or document.converted_from` in `write()`. |
| `packaging/pdf-signer.desktop.in` | Add the MIME types of docx/doc/odt/rtf to `MimeType=` so "Open with" lists the app (see Ask first). |
| `pdf_signer/strings/{en,ru}.py` | New keys, both languages. |
| `tests/…` | See Tests. |

Share save-first needs no code change: a converted document has `path is None`, so `Sharing._save_first`
already shows only "Save as", which calls `save_as()` with the new default name. A test pins it.

## Interfaces

### `core/converter_find.py`
```python
@dataclass(frozen=True, slots=True)
class Converter:
    program: str                       # absolute path or "flatpak"
    prefix: tuple[str, ...] = ()       # args before the soffice args, e.g. flatpak run …
    kind: str = "native"               # "native" | "snap" | "flatpak" (for logs/tests only)
    def argv(self, args: Sequence[str], workdir: Path) -> list[str]: ...  # [program, *prefix', *args]

def find_converter(*, platform: str = sys.platform, which: Callable[[str], str | None] = shutil.which,
                   is_file: Callable[[Path], bool] = Path.is_file, home: Path | None = None) -> Converter | None
```
Linux order: `which("soffice")`, `which("libreoffice")`, `/snap/bin/libreoffice` if a file,
flatpak if `which("flatpak")` and a directory `…/flatpak/app/org.libreoffice.LibreOffice` exists in
`/var/lib` or `~/.local/share` (directory test, no subprocess; flatpak argv prefix is
`run --command=soffice --filesystem=<workdir> org.libreoffice.LibreOffice`). Any other platform:
`None` (task 9 adds a branch in this one function; nothing else changes). Never cached: installing
LibreOffice works without restart. No subprocess, so it is fast enough for the UI thread.

### `core/convert.py`
```python
CONVERTIBLE_SUFFIXES: Final = frozenset({".docx", ".doc", ".odt", ".rtf"})
CONVERT_TIMEOUT: Final = 120.0
def is_convertible(path: Path) -> bool            # suffix.lower() in the set
class ConvertError(Exception): key: str           # "convert.missing" | "convert.failed" | "convert.timeout" | "error.missing"
class ConvertCancelled(Exception)
def build_argv(converter: Converter, profile: Path, outdir: Path, source: Path) -> list[str]
def convert_to_pdf(source: Path, *, cancel: threading.Event | None = None,
                   timeout: float = CONVERT_TIMEOUT, converter: Converter | None = None) -> bytes
```
Exact argv (one element each; `source` is the temp copy):
```
[soffice, "-env:UserInstallation=" + profile.as_uri(), "--headless", "--invisible", "--norestore",
 "--nolockcheck", "--nodefault", "--nologo", "--convert-to", "pdf", "--outdir", str(outdir), str(source)]
```
`converter=None` means call `find_converter()`; tests pass a fake `Converter(program=<script>)`.

`convert_to_pdf` order: (1) converter missing → `ConvertError("convert.missing")` *before* creating
anything; (2) `tempfile.TemporaryDirectory(prefix="pdf-signer-convert-")` (mode 0700) with `profile/`,
`in/`, `out/`; (3) copy source in (`FileNotFoundError` → `error.missing`; other `OSError` →
`convert.failed`); (4) seed `profile/user/registrymodifications.xcu` with macro security
"very high" (`/org.openoffice.Office.Common/Security/Scripting`, `MacroSecurityLevel` = 3; the developer
verifies the key against LibreOffice 26.2 and notes the result); (5) `run_tree(...)`;
(6) outcome TIMEOUT → `convert.timeout`; CANCELLED → `ConvertCancelled`; non-zero exit or start failure
→ `convert.failed`; (7) output = `out/<stem>.pdf`, else the single `*.pdf` in `out/`; verify: exists,
size > 0, `pymupdf.open(stream)` gives `is_pdf`, not `needs_pass`, `page_count >= 1`, else
`convert.failed`; (8) return the bytes. The temp dir is removed in a `finally` (after the kill) on every
path. Logging: `log.info("Conversion of %s finished: %s", suffix, outcome)` only (PY-LOG-3).
Password-protected or corrupt input shows up as no output / bad output → `convert.failed`.

### `core/share/runner.py` (added)
```python
class TreeOutcome(StrEnum): DONE, TIMEOUT, CANCELLED, FAILED
@dataclass(frozen=True, slots=True)
class TreeResult: outcome: TreeOutcome; returncode: int | None
def run_tree(argv, *, timeout: float, cancel: threading.Event | None = None,
             env: Mapping[str, str] | None = None) -> TreeResult
```
`Popen(list(argv), shell=False, stdin/stdout/stderr=DEVNULL, close_fds=True, start_new_session=True)`;
poll every ≤ 0.1 s for exit / `cancel.is_set()` / deadline; on timeout/cancel `killpg(SIGKILL)`;
in `finally` always `killpg` once more (catches `soffice.bin` left after the wrapper exits;
`ProcessLookupError` ignored) and `wait()`. `OSError` on start → `FAILED`. POSIX only; the Windows
variant (job object / `taskkill /T`) is task 9, chosen inside this function.

### `core/document.py`
`PdfDocument.converted_from: Path | None = None`.
`from_converted(data: bytes, source: Path) -> PdfDocument`: `pymupdf.open(stream=data, filetype="pdf")`;
errors (`OSError, ValueError, RuntimeError, FzErrorBase`) → `PdfOpenError("error.invalid")`;
`PdfDocument(doc, None)`; `converted_from = source.absolute()`;
`suggested_path = source.absolute().with_suffix(".pdf")` (always ends in `.pdf`, so it can never
equal the source).

### Save name (`core/save.py`)
`default_save_name(document, suffix="_signed", *, edited=True)`; when `document.path is None` and there
is a `suggested_path`: return it unchanged if `suffix == "_signed" and not edited`; otherwise
`stem + suffix` (so `_signed` after edits, `_flat` for flatten as today). Without `suggested_path`
the old behaviour. Existing callers default to `edited=True` for documents with a path (unchanged result).
Existing test `test_save_without_source_uses_save_as` stays valid (clean stack, no edits).
`save_as` also keeps forcing the `.pdf` suffix, and `write()` passes
`source=document.path or document.converted_from` so a symlink or equal path to the source is refused by
the existing `save.same_file` check.

### Title (`editing.refresh`)
`name = path.name` if saved; else `tr("untitled_from", source=converted_from.name)` if converted; else
`tr("untitled")`. The modified variant uses the same `name`.

### UI
`ConvertActions(window)` (attribute `window.converting`):
- `open(path) -> bool`: if busy → `False`; `converter` check → on `None` show `convert.missing` via
  `window._open_error` and return `False` (no worker, no temp dir). Called by `open_pdf` *after*
  `confirm_discard()`; nothing of the current document is changed until a result arrives.
- Shows `QProgressDialog(tr("convert.progress", name=path.name), tr("convert.cancel"), 0, 0, window)`,
  `WindowModal`, `setMinimumDuration(0)`, `setAutoClose(False)`, `setAutoReset(False)`. Modal, so the old
  document cannot be edited while converting.
- `ConvertWorker(source, cancel_event, convert=self.convert)` on `QThreadPool`; the seam
  `ConvertActions.convert: Callable[[Path, threading.Event], bytes] = convert_to_pdf` is what UI tests
  replace. The worker catches `ConvertError`, `ConvertCancelled` and any other `Exception` (logged
  without path, → `convert.failed`) and emits `done(object)` (a small `ConvertOutcome(data, error_key, cancelled)`).
- Cancel button → `cancel_event.set()`, dialog hidden at once; a late result is ignored.
  `QApplication.aboutToQuit` → set the event and `QThreadPool.waitForDone(3000)` so no process outlives the app.
- Success (GUI thread): `PdfDocument.from_converted` → `window.set_document(doc)`,
  `settings.add_recent(source)`, save settings, refresh recent. Error → `window._open_error(key)`;
  cancelled → status bar `convert.cancelled`; the previous document stays untouched.

### Strings (en / ru)
`convert.missing` "Install LibreOffice: sudo apt install libreoffice-writer" / «Установите LibreOffice: sudo apt install libreoffice-writer»;
`convert.failed` (could not convert; damaged or password-protected); `convert.timeout`; `convert.progress` ("Converting {name}…");
`convert.cancel`; `convert.cancelled`; `untitled_from` ("Unsaved — from {source}"); `open_filter`
("Documents (*.pdf *.PDF *.docx *.DOCX *.doc *.DOC *.odt *.ODT *.rtf *.RTF);;PDF files (*.pdf *.PDF);;All files (*)").
`pdf_filter` stays for Save. Keys are checked by the existing en/ru key-parity test.

## Behaviour on failure
- No LibreOffice: message, nothing started, previous document unchanged.
- Corrupt/password-protected/LibreOffice error/no or invalid output/empty: `convert.failed`, nothing opens.
- Timeout 120 s: process group killed, `convert.timeout`. Cancel: group killed within ~0.1 s, no message.
- Source vanished before the copy: `error.missing`. Disk full while copying: `convert.failed`.
- Any path: temp dir removed, no process left; the source is only read, so a crash cannot change it.
  Running again simply starts a fresh conversion; a crash of the app mid-way leaves at most a
  `pdf-signer-convert-*` dir in `/tmp` (cleaned by the OS), never a half-open document.
- Second open while a conversion runs: refused (`False`).

## Tests
Core, fake converter (a Python script run through `sys.executable`, passed as `Converter`):
- exact argv list incl. `-env:UserInstallation=file://…`, `--convert-to`, `pdf`, `--outdir`, and the input as
  ONE element, for names with spaces, Cyrillic, single and double quotes, a leading `-`.
- `find_converter` with injected `which/is_file/home`: soffice, libreoffice, snap, flatpak, none, non-Linux → `None`.
- none → `ConvertError("convert.missing")` and no temp dir created.
- non-zero exit, exit 0 with no output, empty output, non-PDF output, encrypted PDF output → `convert.failed`.
- timeout (small value) and cancel with a fake that spawns a child and sleeps: both pids dead afterwards.
  Cancel after normal exit with a lingering child also kills it.
- temp dir removed in every case (patch `tempfile.tempdir` to a tmp path and assert it is empty).
- source byte-identical, mtime unchanged, source directory listing identical (no `.~lock.*#`).
- no log record contains the file name or path (caplog).
- `run_tree` unit tests for DONE/TIMEOUT/CANCELLED/FAILED (bad program).
- `default_save_name`: converted, clean → `<name>.pdf`; edited → `<name>_signed.pdf`; flatten → `_flat`; never the source path.
- `from_converted`: path None, `converted_from`, suggested path, bad bytes → `PdfOpenError`.

Real LibreOffice (skip with reason if `soffice` missing; `find_converter()` is the check): build the inputs in the
test with LibreOffice itself from a `.fodt` string with Cyrillic text (→ `.odt` and `.docx` via
`--convert-to`; own temp profile, so it is not an architecture risk). Each: convert, open, search finds the Cyrillic word,
add a signature overlay, bake + `save_pdf` to `<name>_signed.pdf`. Also: a second soffice running with another
profile at the same time does not break the conversion; the `.docx` dir has no lock file afterwards.

UI (pytest-qt, offscreen, `ConvertActions.convert` replaced by a fake that waits on an Event/returns fixture bytes):
open filter string contains the four suffixes; `open_pdf(docx)` shows the progress dialog, then an unsaved
document (`path is None`, title contains the source name, "unsaved"); default Save As name is `<name>.pdf`,
`<name>_signed.pdf` after an overlay; Cancel keeps the previous document and its undo stack and no error box;
missing converter → message with the apt command, no dialog; failure → message, nothing opens; drop of a `.docx`
accepted, `.txt` rejected; Recent entry for a `.docx` re-opens through conversion; Share on a converted document offers only "Save as".

User's live check (KDE/Wayland, real files): open a real Cyrillic `.docx` via File → Open and via drag-and-drop;
sign it; Save → `<name>_signed.pdf`; check in Okular. Open a document while LibreOffice is open with another file: both fine.
Cancel a conversion of a large document; then `pgrep -a soffice` shows nothing of ours. "Open with" from Dolphin on a `.docx`.

## Round 3 additions (user-approved after the security review)

### A. Offline conversion (task.md: "headless, offline")
- Isolation modes, chosen per launcher in `convert.py` (or a new `convert_isolation.py` if it passes 300 lines):
  - Native: argv is prefixed with `unshare --net --map-root-user` when a one-time probe works. Probe: run
    `unshare --net --map-root-user true` (argv list, short timeout, cached in a module-level value, injectable for tests).
    The `unshare` binary is found with `shutil.which`; absent or non-zero exit → probe failed.
  - Flatpak: add `--unshare=network` to the `flatpak run` argv.
  - Snap, or a failed probe: NO refusal (user's decision). Convert anyway in the fallback mode below.
- Mode name returned/logged: `isolated` or `links-disabled`. The log line has only the mode and the target extension, never a path.
- Always (also when isolated) seed the temp profile `registrymodifications.xcu` with: `Writer/Content/Update/Link = 2` (never),
  plus related keys for external images/OLE/fields that the developer verifies on LibreOffice 26.2 (for example
  `Writer/Content/Update/Field`, `Writer/Content/Update/Chart`, and the load option for linked graphics); the developer lists
  the verified keys in notes. Keys that LibreOffice 26.2 does not know are not added.
- Tests: a fake converter that opens a socket fails with `OSError` under isolation (skip with reason if the probe fails on the machine);
  the fallback mode is chosen when the probe is patched to fail and when the launcher is snap; flatpak argv contains `--unshare=network`;
  a real LibreOffice test with a document that has an external image link (local `http://127.0.0.1:<port>` server in the test) converts
  and the server received no request, in both modes (probe patched to fail for `links-disabled`).

### B. ZIP content check
`_has_office_format` must not accept any ZIP. For a ZIP, read `[Content_Types].xml` and accept only if the main part content type is
Word (`...wordprocessingml.document.main+xml`, `...wordprocessingml.template.main+xml`, also the macro-enabled variants `.docm`-style
`...ms-word.document.macroEnabled.main+xml`), or read `mimetype` and accept only `application/vnd.oasis.opendocument.text` and
`application/vnd.oasis.opendocument.text-template`. Content decides, not the suffix: an .odt saved as .docx still converts. An xlsx/pptx/ods
renamed to .docx, a ZIP without either member, or a corrupt ZIP → `convert.failed`, no process started. Tests for each.

### C. Macros
Seed `DisableMacrosExecution=true` (`org.openoffice.Office.Common/Security/Scripting`, the verified path on 26.2) in addition to the
security level. Test: a real LibreOffice test with a document whose macro would write a marker file on load; after conversion the marker does not exist.
If an inert macro document cannot be built reliably in the test, the developer says so in notes and tests the profile content plus the key's presence in the file.

## Risks
- Snap and flatpak LibreOffice run in sandboxes that may not see `/tmp`; flatpak gets `--filesystem=<workdir>`,
  snap cannot be fixed without guessing. They are detected and tried; a failure shows `convert.failed`.
  Only the fake tests cover them on this machine. Not a blocker for the user (native `/usr/bin/soffice`).
- `killpg` after the wrapper has exited and been reaped could in theory hit a reused group id; the window is
  microseconds and the group is ours. A converter that detaches into a new session escapes the kill (soffice does not).
- Documents can reference external links/images; see Round 3 additions A (offline) and C (macros). In `links-disabled` mode a
  key unknown to LibreOffice could leave a fetch possible; the real test with a local server is the check. LibreOffice runs with the user's permissions: the usual risk of opening an untrusted document.
- Profile creation makes the first conversion slower (several seconds); the progress dialog covers it.
- Keep each new file ≤ 300 lines; `main_window.py` is at 289.

## Ask first
- Any new runtime dependency (none expected).
- Packaging: the `MimeType=` addition in `packaging/pdf-signer.desktop.in` is intended and small (add
  `application/vnd.openxmlformats-officedocument.wordprocessingml.document;application/msword;application/vnd.oasis.opendocument.text;application/rtf;text/rtf;`);
  nothing else in packaging, CI or stored settings changes. Do not make the app the default handler.
- Any change to the format of `settings.json`.

## Steps
1. `runner.run_tree` + tests (process group kill, timeout, cancel, child sweep).
2. `converter_find.py` + `convert.py` + string keys + core tests with the fake converter (argv, errors, temp dir, source untouched, logs).
3. `PdfDocument.from_converted`, `default_save_name(edited=…)`, `save_actions` and title changes + tests.
4. UI: `convert_worker.py`, `convert_actions.py`, `open_pdf` branch, open filter, drop, Recent, argv, `.desktop` MimeType + UI tests (incl. Share).
6. Round 3 additions A, B, C with their tests; gate clean again.
5. Real LibreOffice integration tests; gate (ruff, mypy, full pytest) clean; developer notes list the verified macro-security key.
