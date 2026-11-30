# Run PDF Signer from source (Linux, Windows, macOS)

To use a packaged build on Windows or macOS, see [Install PDF Signer](install.md).
Running from source requires Python **3.14** (`requires-python = ">=3.14,<3.15"`).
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
   Windows launchers can pass the document path as an argument. See the [installer instructions](install.md)
   for Explorer file associations.

### Live check on Windows (deferred, no machine yet)

1. Run from source as above. The window opens; the toolbar shows icons.
2. Open a PDF, add a signature and a text, **Save as** a new file, open it in another viewer: elements are in place.
3. Settings → Theme: light, dark, system. All switch without restart.
4. File → Open a `.docx` with Cyrillic text **with Microsoft Word installed**. A progress dialog with Cancel appears, then the PDF opens.
   Word's automation window must stay hidden and an already open Word must stay untouched. Try Cancel once and check in Task Manager that the automation instance exits.
5. Repeat step 4 for `.docx` and `.odt` **with LibreOffice only** (uninstall or rename Word's launcher if needed).
6. Set **classic Outlook** (or Thunderbird) as the default mail program. Choose Share → Mail and verify that a new message
   opens with the PDF attached and the file name as the subject. Close it without sending. If available, include a classic
   Outlook installation that registers its provider through Windows Installer.
   Repeat on a machine with **new Outlook for Windows** (`olk.exe`) only. It lacks Simple MAPI, so the Share menu should
   hide Mail and show the web-mail hint on Show in folder and Copy file. These actions let you attach the PDF manually.
   On a **web-mail-only** machine, verify the same menu and use Show in folder to find the PDF in your browser's attachment picker.
7. Share → Show in folder (try a file name with spaces and Cyrillic): Explorer opens with the file selected.
   Share → Copy file, then paste into Explorer and into a chat app: a real file arrives.
8. Share → Telegram (installed): chat picker with the file; not installed: no Telegram item.
   Share → WhatsApp (desktop, installed): the app opens, paste the file. Share → WhatsApp / Evernote (web): the browser opens, paste or drag the file.
9. Run `python -m pdf_signer file.pdf` and confirm that the file opens.
10. Note anything that looks wrong (fonts, sizes on a scaled display, dialogs).

The Windows system Share dialog is not in this task (decision Q5).

## macOS 13+ (Apple Silicon only)

Intel Macs are not supported: PyMuPDF 2.2 publishes no macOS x86_64 package (user decision, 2026-11-30).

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
3. Shortcuts use Cmd on macOS (Cmd+O, Cmd+S, Cmd+Shift+S, Cmd+Z, Cmd+Shift+Z, Cmd+F, Cmd+G / Cmd+Shift+G, Cmd+Q).
   F-key shortcuts (F3, F4) need Fn. Cmd+scroll zooms.

### Live check on macOS (deferred, no Mac yet)

Use a disposable PDF for the sharing and Dock file-opening checks.

1. Steps 1 to 3 and 10 of the Windows list (open, sign, save, themes, look).
2. Open a `.docx` with **Microsoft Word installed**. Word may ask once for Automation permission
   (System Settings → Privacy & Security → Automation): allow. A file-access prompt from Word is a defect: report it.
   Repeat with a document already open in Word. Cancel a conversion and verify that PDF Signer closes only its private document
   and restores Word's automation security. If PDF Signer itself crashes between changing that setting and restoring it,
   macros can remain disabled for automation until you restart Word.
3. With Word absent and **Pages** installed: `.docx` opens through Pages; Pages briefly shows a window; an `.odt` goes to LibreOffice
   or shows "Install Microsoft Word or LibreOffice…". Pages that was closed before stays closed afterwards.
   Repeat with a document already open in Pages and cancel once. Check that your document stays open and unchanged.
   For both apps, if you quit and relaunch the app during conversion, the replacement may receive PDF Signer's
   cleanup quit or, for Word, its automation-security restore. Use a disposable unsaved document in the
   replacement instance and verify that any cleanup quit uses the app's default save prompt.
4. With only LibreOffice (`/Applications/LibreOffice.app`): conversion works, also while LibreOffice is open.
5. Set Apple Mail as the default mail app and choose Share → Mail. Confirm that Apple Mail composes a
   message with the PDF attached and its filename as the subject. Open Share → Share sheet… and try
   sending to yourself with Messages and AirDrop. With Telegram or WhatsApp installed, try each app
   entry and its sharing extension if listed. With another mail app as default, look for that app's
   sharing extension in Share sheet….
6. Choose Show in folder and confirm that Finder selects the PDF. Choose Copy file and paste it into
   Finder and a chat app. Choose Yahoo Mail (web), confirm that Yahoo opens in the default browser
   and Finder reveals the PDF, then compose a message and paste or drag in the attachment.
7. **Dock drop**: with the installed app running, drop a PDF on the **PDF Signer**
   Dock icon. The PDF must open in the running window.

## Installed app live checks

Use the matching artifact and the steps in [Install PDF Signer](install.md).

- On macOS (expected around 2026-12-07), install from a browser-downloaded DMG and
  check the Gatekeeper prompt, Finder **Open With**, the app icon, the Dock drop,
  and Word or Pages Automation prompts. If you choose PDF Signer as the default
  for a PDF, double-click one and confirm that the right document opens.
- On Windows, check the SmartScreen prompt, the Start-menu entry and icon,
  Explorer **Open with** and **Choose another app**, and uninstall from Settings.
  If you choose PDF Signer as the default for a PDF, double-click one and confirm
  that the right document opens. Check that installation leaves your previous
  default in place until you choose a new one. With a desktop mail client
  registered, choose **Share → Mail** in the installed app and confirm that
  the compose window opens with the PDF attached.
- After either uninstall, verify that your data folder and signature library remain.

## CI checks (GitHub Actions)

The CI workflow runs the full suite, the ruff/mypy gate and real LibreOffice tests
on Ubuntu 24.04, Windows Server 2025, and macOS 15 on Apple Silicon. On Windows and macOS it also runs
the `real_desktop` tests and captures the main window, toolbar, File menu and full desktop in light and dark themes.
Windows and macOS also capture the open Share menu. Windows tests check MAPI registration and the helper export, argument handling,
Explorer launch and the native clipboard file list. Use the Windows live check above to verify mail compose and attachment
delivery, the Explorer selection, and pasting into Explorer and chat apps.
macOS tests check PyObjC import, file URL round-tripping, native share service discovery, Finder launch,
and the file URL on the native pasteboard. Use the macOS live check for compose and delivery through
Apple Mail, Messages, AirDrop, Telegram and WhatsApp.
The Actions run summary holds `screenshots-<id>` and the JUnit XML in `reports-<id>` for 14 days.
The separate **Package** workflow builds the Windows x64 installer and macOS arm64
disk image. It opens a sample PDF in the installed Windows app and in the macOS
app copied from the disk image, captures the desktop, and checks that the app
exits cleanly. It also checks Windows registry entries, uninstall and the installed
MAPI helper's usage exit, and sends a file-open event through LaunchServices on
macOS. See `screenshots-built-windows`
and `screenshots-built-macos-arm` in the run summary.
On failure, open the named step and look for the pytest test ID or the screenshot filename in the log.
If a test takes more than three minutes, pytest prints its stack and exits. The verbose log identifies the timed-out test and preceding failures.
The workflow runs on pull requests, pushes to `main` and `harness/**`, and manual dispatch. The live checks above cover Word, Pages, mail clients,
Telegram, WhatsApp, the share sheet, Dock drop and "Open with" from Explorer/Finder (see `docs/design/task-010.md`).

For the Linux live check, launch PDF Signer once with a PDF argument and once with a `.docx` argument. Check that
both open and that File → Open, Save, Undo, Redo, Find and zoom still work from the keyboard.
