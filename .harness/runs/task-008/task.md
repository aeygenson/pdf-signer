PDF Signer, task 8: open Word and LibreOffice documents by converting them to PDF (docs/design.md 3.8; section 9 item 10; section 10 item 8).

Why: the user often gets contracts as .docx or .odt and wants to sign them like a PDF without opening another program.

Source of truth: docs/design.md 3.8, 5, 8a, 9 item 10; docs/architecture.md (cross-platform rule); docs/python-guidelines.md (all rules; the ruff/mypy gate must stay clean). Tasks 1-7 are done and merged. Build on them and do not restructure them. Reuse the subprocess helpers in core/share/runner.py where they fit (argv lists, no shell, timeouts) instead of writing a second runner.

Machine facts (checked by the orchestrator): LibreOffice 26.2.7.3 is installed, /usr/bin/soffice.

## What the user gets
1. File → Open, drag-and-drop, "Open with" (command-line argument) and Recent files accept .docx, .doc, .odt and .rtf as well as .pdf. The open-dialog filter lists them.
2. The document is converted to PDF with the installed LibreOffice (headless, offline), off the UI thread. A progress indicator with a Cancel button is shown. Cancel and time-out (a sensible limit, for example 120 s) kill the whole LibreOffice process tree and leave no stray processes.
3. The result opens as a new, UNSAVED PDF document (the title shows it is unsaved and comes from <name>.docx). The source .docx/.odt is never changed. Save offers <name>.pdf next to the source, or <name>_signed.pdf when overlays or signatures were added. It never offers the source path itself. Save-first in Share works the same way.
4. The user's own running LibreOffice is not disturbed. The conversion uses a separate temporary profile (-env:UserInstallation=file://<temp dir>), and the temp dir is removed afterwards. Macros never run.
5. No LibreOffice: a clear translated message, "Install LibreOffice: sudo apt install libreoffice-writer". Do not run a conversion that cannot work. The check is fast and done when the user opens such a file.
6. Conversion failure (corrupt file, password-protected document, LibreOffice error or no output): a translated message, and nothing opens. No hang.

## Rules
- Qt-free core module (for example core/convert.py; split if it passes 300 lines): find the converter, build argv, run with a time-out in a temp dir, verify the output (exists, is a PDF that PyMuPDF opens, not empty), return the bytes or path. The UI only shows progress, cancel and errors.
- Paths with spaces, Cyrillic and quotes go as single argv elements. Never use a shell. The input file is opened read-only, or copied to the temp dir first if that is needed to keep LibreOffice from writing lock files next to the source. The architect decides and tests that no ~lock file is left next to the source.
- Cross-platform now: the converter lookup sits behind a small function, so Windows (soffice.exe in Program Files) and macOS (/Applications/LibreOffice.app/Contents/MacOS/soffice) can plug in during task 9 with no UI change. Only Linux is built now (PATH plus the snap and flatpak forms if present: detect, do not guess).
- Logs: the target extension and outcome only. Never the full path or document content (PY-LOG-3).
- No new runtime dependency without asking. Files <= 300 lines, strings ru and en, gate clean.

## Acceptance (tests plus the user's live check)
- Unit tests with a fake converter: the exact argv, including temp profile, --convert-to pdf, --outdir and the input as one element, for paths with spaces, Cyrillic and quotes. Also: no converter gives the message; non-zero exit, no output and invalid PDF output give the error; time-out and cancel kill the process and its children (a fake that spawns a child and sleeps); the temp dir is removed in every case; the source file is byte-identical and no lock file is left next to it.
- Real LibreOffice integration tests, skipped with a reason when soffice is missing: a .docx and an .odt with Cyrillic text, built in the test (python-docx is not a dependency, so make them with LibreOffice itself from .txt/.fodt, or commit tiny fixtures with no personal data). Each converts, opens, its text is found by search, and it saves to <name>_signed.pdf after adding a signature overlay.
- UI tests (pytest-qt, offscreen): the open filter includes the new types; opening a .docx shows progress, then an unsaved document; the default save name is correct; Cancel leaves the previous document as it was.
- The user's live check on KDE/Wayland: open a real .docx with Cyrillic (File → Open and drag-and-drop), sign it, save it as <name>_signed.pdf, and check it in Okular. Open a document while LibreOffice is already open with another file: both are fine. Cancel a conversion.
