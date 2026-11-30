# task-012 (plan item 10a-2): Word and Pages converters, four follow-ups

Source of truth: `docs/design/task-010.md` Step 4 (section C "Word (Windows) script", "Link-update guard",
"macOS Word guard", "Word / Pages (macOS)", the Q1, Q3, Q6 decisions, the Q2 accepted network risk).
This file only maps that to files and tests and adds the four follow-ups. Where it is silent, task-010 applies.
macOS = Apple Silicon only; no Intel code or CI job.

## Goal

On Windows `.docx/.docm/.dotx` open through Word, then LibreOffice; on macOS Word, then Pages (`.docx .doc .rtf`),
then LibreOffice. Word/Pages that cannot be used fall back silently to the next converter. Linux is unchanged
(LibreOffice only). Four earlier review findings are closed.

## Out of scope

Share (steps 5-6), PyObjC, Open-with, Intel macOS, Word network isolation (accepted risk Q2), changing Word's
global Options (never), any redaction topic, a real Word/Pages run in CI (not installed on runners).

## Already in the tree (do not redo)

`core/office/word_guard.py` (`word_link_risk`, `WORD_SUFFIXES`), `convert_types.ConverterUnavailable`,
the fallback loop in `convert.py::_convert`, `run_tree(capture=True)`, the Windows job object, `Probe.registry`,
strings `convert.unavailable`, `convert.missing.windows/.macos`.

## Changes

### 1. Detection and order: `core/converter_find.py` (<=300 lines; move helpers out if needed)
`find_converters(suffix, *, probe)` returns per OS: Linux `[LO]`; Windows `[Word, LO]`; macOS `[Word, Pages, LO]`,
each only if `suffix in converter.suffixes` and detected without starting a process (rules in task-010 section C:
Word registry CLSID **and** App Paths `Winword.exe` is a file; `%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe`
`is_file`, no PATH search; macOS `.app` dirs in `/Applications`, `/System/Applications` (Pages), `~/Applications`;
`/usr/bin/osascript` is a file). Word `suffixes = WORD_SUFFIXES`; Pages `{.docx,.doc,.rtf}`.
Put the detection functions in new `core/office/detect.py` to keep size down.

### 2. `core/office/script_run.py` (new)
`run_helper(argv, env, cancel, timeout) -> HelperResult(status, outcome, output, returncode)`;
`HelperStatus = OK | UNAVAILABLE | FAILED | CANCELLED | TIMEOUT`. Uses `run_tree(capture=True)`. The status comes from the
**last non-empty stdout line** `PDFSIGNER:ok|unavailable|failed` (also `PDFSIGNER:state:<running|stopped>:<value>` parsed by
macOS Word, see 5). A nonzero exit or missing final marker is FAILED, except that Word on Windows
treats a verified PowerShell startup denial as unavailable. Verification uses a process-creation
denial or a native denial exit code with empty stdout. The constant script writes
`PDFSIGNER:started` before Word automation. An unexplained exit, explicit document failure,
Cancel, and timeout remain terminal. The standard helper mapping lives in
`raise_for(result)`: CANCELLED→`ConvertCancelled`, TIMEOUT→`ConvertError("convert.timeout")`, UNAVAILABLE→`ConverterUnavailable`,
FAILED→`ConvertError("convert.failed")`. Logs: converter name and status only.

### 3. Word on Windows: `core/office/word_windows.py` (script constant in `word_windows_script.py`)
Exactly task-010 section C: argv `[powershell.exe, -NoProfile, -NonInteractive, -ExecutionPolicy, Bypass, -EncodedCommand, b64]`,
UTF-16LE base64 of a **constant** script; paths only in env `PDFSIGNER_SRC`, `PDFSIGNER_OUT`, `PDFSIGNER_PID`
(`outdir.parent/"word.pid"`); script steps 1-7 (new `Word.Application` never `GetActiveObject`; PID of new `/Automation` WINWORD;
`Visible=$false`, `DisplayAlerts=0`, `AutomationSecurity=3` read back, else `PDFSIGNER:unavailable`; `Documents.Open` ReadOnly,
dummy passwords, `AddToRecentFiles=$false`, no `Options.*`; `ExportAsFixedFormat(out,17)`; `Close(0)`; `Quit(0)`; ok).
`convert()` first calls `word_link_risk(src)`; risk → `ConverterUnavailable` **before** any process starts.
On cancel/timeout/failure after the run the converter reads the pid file (digits only, 1-10 chars, else ignore) and runs
`%SystemRoot%\System32\taskkill.exe /PID n /T /F` through `run(timeout=5)`. Nothing is killed when no pid file exists.

### 4. Pages on macOS: `core/office/pages_macos.py`
AppleScript constant, `on run argv`, `item 1 of argv`=src, `item 2`=out, used only as `POSIX file (item n of argv)`.
argv `["/usr/bin/osascript","-e",line,...,src,out]`. Records `application "Pages" is running` first, opens, exports PDF,
closes **our** document `saving no`, quits only if it was not running. Errors inside the script: -1743, -600, -10810 →
`PDFSIGNER:unavailable`; others `failed`. Cleanup on cancel/timeout: see 5 (same cleanup run, mode `pages`).

### 5. Word on macOS and follow-up 1: `core/office/word_macos.py`, `word_macos_script.py`, `core/office/mac_cleanup.py`
Group Container workspace `~/Library/Group Containers/UBF8T346G9.Office/pdf-signer-<random>/` (mode 0700, made and removed
by Python, `ConverterUnavailable` if the container is missing; the PDF is moved to `outdir`). Same `word_link_risk` guard first.

**Follow-up 1 (restore Word's automation security survives Cancel/time-out).** Killing osascript can skip an `on error`
block, so the restore must not depend on the main script:
1. `convert()` runs a short **probe** script (`mode probe`, 5 s, not cancellable) that only reads: prints
   `PDFSIGNER:state:running:<n>` (Word running, `n` = current automation security integer) or `PDFSIGNER:state:stopped:0`.
   It never launches Word. Any other result → `ConverterUnavailable` (cannot guarantee a restore).
2. The main script (`mode convert`) sets force disable (`3`), reads it back (not 3 → unavailable, no `open`), opens read-only,
   exports, closes our document, and attempts its own restore. Its order is tested.
3. **Always** in a Python `finally` (after normal end, error, Cancel, time-out): run `mode cleanup` script with argv
   `[state, value, document name]` via `run(timeout=5)`, **not cancellable**: close our document if open (`saving no`);
   if state was `running`: set automation security back to `value`; if `stopped`: `quit` Word (a Word we started loses the setting).
   One retry on failure.
4. If the cleanup still fails (non-zero or no `PDFSIGNER:ok`): log a warning (no paths) and set a module-level flag
   `_unsafe`; while it is set `WordMacConverter.convert` raises `ConverterUnavailable` for the rest of the session, and
   `find_converters` omits Word. Word is thus never used again when the restore is not guaranteed. A hard crash of our
   process between steps 2 and 3 is accepted and listed in run-from-source (a restart of Word resets the setting).
Pages and the Word-Windows path have no shared security setting; they use only the "quit if we started it / close our document" part.
`mac_cleanup.py` holds the cleanup script and `run_cleanup(app, state, value, name) -> bool`, shared by Word and Pages.

### 6. `core/convert.py` (<=300 lines) — follow-up 2 and stale cleanup
- `_copy_source` bounded for ZIP candidates: new constant `ZIP_PACKAGE_LIMIT = 64 MiB` in `core/zip_bounds.py`, reused by
  `convert_archive.py` and `word_guard.py` instead of their private copies. Open the source once, `fstat` the descriptor
  (regular file, else `convert.failed`); a candidate is suffix `.docx/.odt` or first bytes `PK`; if `st_size > limit` →
  `ConvertError("convert.failed")` **before** any byte is copied; copy in chunks of 1 MiB and stop with
  `convert.failed` and delete nothing outside the workspace when more than `limit` bytes arrive (the file grew). Non-ZIP
  (`.doc`, `.rtf`) are not bounded (as today). `_has_office_format` and `is_writer_archive` (directory checks) then run on the
  **private copy** as today.
- `core/office/stale.py::remove_stale(base, prefix, max_age=3600, now)`: removes direct children dirs named `<prefix>*`, not
  symlinks, owned by the user (POSIX), older than 1 h; best-effort, never raises, logs counts only. Called at the start of
  `convert_to_pdf` for `tempfile.gettempdir()`/`pdf-signer-convert-` and, on macOS, the Office container/`pdf-signer-`.

### 7. Follow-up 3: `core/save.py`, `core/document.py`, `ui/save_actions.py`
Make Save refuse before commit what reopen would refuse. In `document.py` export `WINDOWS_PDF_LIMIT` (rename of the private
constant, same value 128 MiB) and `def reopen_limit_exceeded(size: int) -> bool` (true only on Windows when `size > limit`).
`save_pdf` raises `SaveError("error.pdf_too_large")` when `reopen_limit_exceeded(len(data))` **before** `atomic_write_bytes`
(the existing file stays untouched, no temp file). `save_actions.write` already shows `window._open_error(error.key)`.
Existing string `error.pdf_too_large` is used (en/ru exist); its text says "Open a smaller PDF" — change it in both languages
to also fit saving: "This PDF would exceed 128 MiB, which this program cannot reopen on Windows." Linux/macOS: no limit, unchanged.

### 8. Follow-up 4: `.github/workflows/ci.yml`, macOS install step only
Replace the one-retry block by a loop of up to 4 attempts: `brew install --cask libreoffice`; on failure
`brew update` (failure only logged), `sleep $((attempt*30))` (30, 60, 90 s), retry. After the last attempt print
`::error::LibreOffice cask install failed after 4 attempts (checksum mismatch right after a release?). Re-run the job later.`
and `exit 1`. Keep `timeout-minutes` at 10 → raise to 15 for this step. Do not skip LibreOffice; the later
presence check stays.

### 9. Strings (ru + en, parity test)
Update `convert.missing.windows` to "Install Microsoft Word or LibreOffice to open this document." and `convert.missing.macos`
to "Install Microsoft Word or LibreOffice. Pages opens only .docx, .doc and .rtf."; `convert.unavailable` to
"Could not use the installed office program. Close it and try again, or install LibreOffice. On macOS, allow control in
System Settings → Privacy & Security → Automation." (ru same meaning); `error.pdf_too_large` as in 7. Check that no
existing test asserts the old texts.

### 10. Docs the developer touches
`docs/run-from-source.md`: add the accepted crash window of 5.4, drop the "planned" wording for Word/Pages checks.
`docs/architecture.md` §11 already lists `core/office/`; no change.

## Interfaces (names fixed)
`script_run.run_helper`, `HelperStatus`, `HelperResult`, `raise_for`; `WordWindowsConverter`, `WordMacConverter`,
`PagesConverter` (all with `name` = `"word"|"word"|"pages"`, `suffixes`, `convert(src, outdir, cancel, *, timeout)`);
`mac_cleanup.run_cleanup`; `stale.remove_stale`; `zip_bounds.ZIP_PACKAGE_LIMIT`; `document.WINDOWS_PDF_LIMIT`,
`reopen_limit_exceeded`. No user text ever inside PowerShell or AppleScript source; `powershell.exe`, `taskkill.exe`,
`osascript` by absolute path; `shell=False`.

## Behaviour on failure
- Word/Pages not startable, no Automation permission, no container, link risk, security not readable/forceable → next converter
  (`convert.unavailable` if none). Broken/password document → `convert.failed`, no fallback. Cancel → `ConvertCancelled`;
  timeout → `convert.timeout`; in both, trees are killed and the cleanup of 3/5 runs. Workspace and container folder are removed.
- Running again after a crash starts clean (fresh dirs, stale cleanup, cleanup is idempotent: closing a missing document and
  restoring the same value are no-ops).
- Save too large on Windows: error, destination unchanged. Too-large ZIP source: `convert.failed`, nothing copied.

## Tests (new files; Linux, fakes via injected `run_tree`/`run`/`Probe`)
1. Detection and order per OS (Probe with `os=` WINDOWS/MACOS/LINUX): Word registry CLSID only (no App Paths) → no Word; powershell missing;
   `.odt` on macOS skips Word and Pages; `.doc` skips Word (guard), `.rtf` Pages only; Linux list unchanged.
2. Exact argv/env/script for each converter with names `a b.docx`, `Договор №1.docx`, `it's.docx`, `q"uote.docx`,
   `a;b&c$d.docx`, `$(touch x).docx`, ``a`b.docx``, `a;b.docx`, `-x.docx`: script text contains none of them; path is one element
   (env value or argv); `-EncodedCommand` decodes to the constant; `set automation security` precedes `open` in the macOS text.
3. Result mapping: ok/unavailable/failed/no marker/non-zero exit; Windows PowerShell startup denial
   tries LibreOffice, while an explicit Word document failure or unexplained exit ends the chain;
   fallback chain Word→Pages→LibreOffice; all unavailable; cancel and
   timeout end the chain and do not try the next converter; risky docx never reaches the runner (runner mock not called).
4. Follow-up 1: fake runner for macOS Word: probe values restored in cleanup argv after normal, failure, Cancel and time-out; Word
   `stopped` → cleanup quits; probe failure → unavailable with no `open`; cleanup failing twice → `_unsafe`, later convert is
   unavailable and `find_converters` omits Word; cleanup is not cancellable (called with `cancel=None`).
5. Windows pid-file route: taskkill argv exact; non-numeric pid file ignored; no file → no kill.
6. Follow-up 2: a `.docx` larger than `ZIP_PACKAGE_LIMIT` (sparse file, `st_size` patched) is refused with zero bytes copied; a file growing
   during copy (chunk reader fake) stops at the limit; non-regular source refused; normal docx still converts; `.rtf` unbounded.
7. Follow-up 3: `save_pdf` with `reopen_limit_exceeded` true (patched `current_os`/size) raises `error.pdf_too_large`, the destination and
   directory are unchanged; Linux (limit off) saves; boundary exactly 128 MiB allowed, +1 refused (patched limit small).
8. Stale cleanup: old dirs with prefix removed; fresh, other-prefix, symlinks and files untouched; errors swallowed.
9. Follow-up 4: a test reads `ci.yml` and asserts the macOS step has a loop, `brew update`, `sleep`, the `::error::` text and `exit 1`
   (and that LibreOffice is not made optional). i18n parity, every new key used, files <=300 lines, ruff and mypy x3 platforms.
10. Real LibreOffice test on Linux stays; `.docx` still converts with LibreOffice only.

## What CI proves / does not prove
CI proves: scripts and argv, escaping, guard, detection, fallback, cleanup logic, size checks, the retry text; on the real runners
the tests above plus the existing LibreOffice conversion. CI does **not** prove: a real Word/Pages run, `New-Object -ComObject`
creating a separate instance, the Group Container location and sandbox prompts, Automation permission, the automation-security
restore on a real shared Word, taskkill of the real instance. These are the user's deferred live checks (run-from-source.md).

## Risks
Network cannot be isolated for Word/Pages (accepted, Q2). Probe/cleanup add up to ~10 s on the shared Word path when it hangs.
A crash of our process between set and restore leaves Word with macros disabled until Word restarts (safe direction, documented).
A Word window the user opens in the same second as the pid-file step may be mis-identified (accepted, task-010).
Pages can show a modal sheet (missing fonts) and run into the timeout.
If the user quits and relaunches Word or Pages during a conversion, the replacement instance may receive
a name-addressed Word security restore or app quit. The user accepted this residual risk. App quits use
the default save prompt so the user can keep unsaved changes.

## Ask first
New runtime dependency; pywin32/comtypes; changing `Options.*` in Word; any CI change beyond the macOS install step; changing
`OfficeConverter`, `run_tree` or `ShareBackend` signatures.

## Steps (one developer round)
1. `zip_bounds` constant, bounded `_copy_source`, `stale.py`, tests 6, 8.
2. `save_pdf` limit, string change, test 7.
3. `script_run`, `detect`, `word_windows(+script)`, tests 2 (Windows), 3, 5.
4. `mac_cleanup`, `word_macos(+script)`, `pages_macos`, tests 2 (macOS), 4.
5. `converter_find` order, strings, tests 1.
6. CI retry loop, test 9, docs.
7. Full suite and gate on Linux; notes list what only CI/live can show.
