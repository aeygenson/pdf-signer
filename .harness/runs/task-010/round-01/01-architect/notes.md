# task-010 (10a Windows + macOS): design, waiting for your answers

Design: `docs/design/task-010.md`. Also new: `docs/run-from-source.md` (run steps and the deferred live check),
and a small edit to `docs/architecture.md` (the OS-code rule now names `core/office/`).
I read only; nothing was run (architect role, docs only).

## Main decisions
1. One selection point per area: `core/platform.py` (OS + injectable `Probe`), `converter_find.py` (converters), `core/share/backends.py` (share).
   Every per-OS branch is testable on Linux with fakes; real runners prove the real APIs.
2. Converters become objects with `convert(src, outdir, cancel)`; LibreOffice code moves into `core/office/`; Word (PowerShell), Word/Pages (AppleScript) added.
   If Word/Pages cannot be driven, the next converter in the list is used.
3. CI: Ubuntu, Windows, macOS arm + Intel. Full suite plus ruff/mypy (mypy for all three platform views), LibreOffice installed on runners,
   screenshots of the real Qt window (light/dark, toolbar, menu) as artifacts. A screenshot failure fails the job.

## Questions (my recommended answer in brackets; answer "yes" to accept all)
1. **Word on Windows via PowerShell** (`-EncodedCommand`, fixed script, paths in environment variables), no pywin32/comtypes? [yes]
2. **Network isolation is impossible** for Word (Win/Mac), Pages, and LibreOffice on Windows/macOS (Linux keeps `unshare`). Mitigations: macros forced off,
   read-only open, no link/field update, Word's global Options not touched. Accept the remaining risk (a document with remote images/templates can make
   Word/Pages fetch them)? Alternative: put LibreOffice first on Windows/macOS (contradicts your order). [accept]
3. **Word/Pages on macOS are shared apps**: no "kill the whole tree"; we kill our helper, close only our document, quit the app only if we started it;
   a window may flash. Pages cannot open `.odt` (goes to LibreOffice). Word for Mac needs a work folder in its container (sandbox). [accept]
4. **New dependency for the macOS share sheet: PyObjC** (`pyobjc-core`, `pyobjc-framework-Cocoa`, exact pins, installed only on macOS, MIT licence).
   Without it the share sheet and Apple Mail attachment cannot be done reliably on both Intel and Apple Silicon. Mail = Apple Mail compose when Apple Mail is
   the default; another default mail app is reached through the Share submenu only if it has a sharing extension. [yes]
5. **Windows system Share dialog**: not in 10a. It needs WinRT window interop that cannot be written or tested without a Windows machine, and a silent failure is likely.
   Windows mail = Simple MAPI (classic Outlook, Thunderbird); no MAPI client = "Show in folder" / "Copy file" + web-mail hint. Add the Share dialog after the live check? [defer]
6. CI uses only first-party actions (checkout, setup-python, upload-artifact) pinned by major tag, installs LibreOffice from choco/brew/apt, no secrets,
   runner labels `ubuntu-24.04`, `windows-2025`, `macos-15`, `macos-15-intel` (from my memory; the orchestrator checks the first run). [yes]

## What I could not confirm (flagged in the design as unproven until the live check)
- `New-Object -ComObject Word.Application` starts a separate instance; the pid-file kill finds the right `WINWORD.EXE`.
- Word for Mac Group Container route (`UBF8T346G9.Office`); AppleScript terms for Word/Pages; Telegram `open -a`; `NSSharingService.sharingServicesForItems_` still present.
- No web tool was available to check current runner labels or PyObjC cp314 wheels.

## Next
After your answers: architect updates the design (if any answer is "no") and `docs/design.md` 3.8/3.9, then the developer starts at Step 1 of 8.
