# Run PDF Signer from source (Linux, Windows, macOS)

No installer yet (task 10b). Python **3.14** is required (`requires-python = ">=3.14,<3.15"`).
Data folders: Linux `~/.config/pdf-signer` and `~/.local/share/pdf-signer`;
Windows `%APPDATA%\pdf-signer`; macOS `~/Library/Application Support/pdf-signer`.

## Windows 10/11

1. Install Python 3.14 from python.org (tick "Add python.exe to PATH") and Git.
2. In PowerShell:
   ```
   git clone <repository-url> pdf-signer
   cd pdf-signer
   py -3.14 -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -e .
   python -m pdf_signer
   ```
   If scripts are blocked: `Set-ExecutionPolicy -Scope Process Bypass` for this window only.
3. Open a PDF: `python -m pdf_signer C:\path\file.pdf` or File → Open.

### Live check on Windows (deferred, no machine yet)

1. Run from source as above. The window opens; the toolbar shows icons.
2. Open a PDF, add a signature and a text, **Save as** a new file, open it in another viewer: elements are in place.
3. Settings → Theme: light, dark, system. All switch without restart.
4. File → Open a `.docx` with Cyrillic text **with Microsoft Word installed**. A progress dialog with Cancel appears, then the PDF opens.
   Word's own window must not appear and an already open Word must stay untouched. Try Cancel once: no `WINWORD.EXE` left in Task Manager.
5. Repeat step 4 for `.docx` and `.odt` **with LibreOffice only** (uninstall or rename Word's launcher if needed).
6. Share → Mail: the default mail program opens a new message with the PDF attached (classic Outlook or Thunderbird).
   With a webmail-only machine: no Mail item, a hint about web mail.
7. Share → Show in folder: Explorer opens with the file selected. Share → Copy file, then paste into Explorer and a chat app.
8. Share → Telegram (if installed): chat picker with the file. Share → WhatsApp / Evernote (web).
9. Right-click a `.pdf` → Open with → python (or run `python -m pdf_signer file.pdf`): the file opens.
10. Note anything that looks wrong (fonts, sizes on a scaled display, dialogs).

The Windows system Share dialog is not in this task (decision Q5).

## macOS 13+ (Intel and Apple Silicon)

1. Install Python 3.14 (python.org installer or `brew install python@3.14`) and Git (Xcode command line tools).
2. In Terminal:
   ```
   git clone <repository-url> pdf-signer
   cd pdf-signer
   python3.14 -m venv .venv
   source .venv/bin/activate
   pip install -e .
   python -m pdf_signer
   ```
   `pip install -e .` also installs PyObjC on macOS (share sheet).
3. Shortcuts use Cmd instead of Ctrl (Cmd+O, Cmd+S, Cmd+Shift+S, Cmd+Z, Cmd+Shift+Z, Cmd+F, Cmd+G / Cmd+Shift+G, Cmd+Q).
   F-key shortcuts (F3, F4) need Fn. Cmd+scroll zooms.

### Live check on macOS (deferred, no Mac yet)

1. Steps 1 to 3 and 10 of the Windows list (open, sign, save, themes, look).
2. Open a `.docx` with **Microsoft Word installed**. Word may ask once for Automation permission
   (System Settings → Privacy & Security → Automation): allow. A file-access prompt from Word is a defect: report it.
3. With Word absent and **Pages** installed: `.docx` opens through Pages; Pages briefly shows a window; an `.odt` goes to LibreOffice
   or shows "Install Microsoft Word or LibreOffice…". Pages that was closed before stays closed afterwards.
4. With only LibreOffice (`/Applications/LibreOffice.app`): conversion works, also while LibreOffice is open.
5. Share → Mail (Apple Mail compose with the PDF attached); Share → Share: submenu with Messages, AirDrop, WhatsApp/Telegram if installed; pick Messages.
6. Share → Show in folder (Finder reveals the file); Copy file, paste into Finder and a chat app.
7. **Dock drop**: with the program running (started from the `.app` is task 10b, so start `python -m pdf_signer` and drop a PDF on the **Python**
   Dock icon, or use Finder "Open With" once an app bundle exists). The PDF must open in the running window. Report if nothing happens.

## What the automatic CI already shows (GitHub Actions)

Tests on Ubuntu, Windows and macOS (Apple Silicon and Intel); LibreOffice conversion on all three; the real Qt window with light and dark theme
as screenshots in the run's Artifacts (`screenshots-windows`, `screenshots-macos-arm`, `screenshots-macos-intel`, `screenshots-linux`).
Not shown by CI: Word, Pages, mail clients, Telegram, WhatsApp, the share sheet, a real Dock drop (see `docs/design/task-010.md`).
