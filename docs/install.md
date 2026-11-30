# Install PDF Signer

In the repository's **Actions** tab, open a successful **Package** run for the
revision you want. Download the artifact for your operating system from the run
summary and unzip it. Artifacts are kept for 14 days.

The installers include Python. PDF Signer finds LibreOffice, Microsoft Word and
Pages at run time when you need document conversion.

## Windows x64

1. Download **windows-installer** and run
   `PDF-Signer-<version>-windows-x64-setup.exe`. The setup installs for your
   Windows account without administrator rights and adds **PDF Signer** to Start.
2. If Microsoft Defender SmartScreen prompts about the unsigned installer or app,
   choose **More info → Run anyway**.
3. Right-click a PDF, DOCX, DOC, ODT or RTF file and choose **Open with → PDF Signer**.
   Use **Choose another app** if Windows offers it. If you want double-click to
   use PDF Signer for that file type, choose **Always** yourself in that dialog.
   Installation leaves your existing defaults in place.
4. To remove the app, close it and open **Settings → Apps → Installed apps**.
   Find **PDF Signer** and choose **Uninstall**.

Settings and the default signature library live in `%APPDATA%\pdf-signer`.

## macOS on Apple Silicon

The bundle requires macOS 14.4 or newer, the minimum supported by its Qt version.
[Qt 6.12 supported platforms](https://doc.qt.io/qt-6.12/supported-platforms.html)

1. Download **macos-dmg** and open `PDF-Signer-<version>-macos-arm64.dmg`.
   Drag **PDF Signer.app** to **Applications**, then eject the disk image.
2. For the first launch, Control-click or right-click the installed app and
   choose **Open → Open** if macOS offers that option. If macOS blocks it, try
   opening the app, then go to **System Settings → Privacy & Security → Open Anyway**.
   Confirm **Open** in the dialog. The bundle uses an ad-hoc signature and has
   no Developer ID signature or notarization.
3. In Finder, right-click a PDF, DOCX, DOC, ODT or RTF file and choose
   **Open With → PDF Signer**. To set PDF Signer as your default for that file
   type yourself, select a file, use **Get Info → Open with → PDF Signer**,
   then choose **Change All**. Installation leaves your existing defaults in place.
4. To remove the app, quit it and drag **PDF Signer.app** from **Applications** to the Bin.

Settings and the default signature library live in
`~/Library/Application Support/pdf-signer`. macOS can ask for Word or Pages
Automation permission again after an update to an ad-hoc signed build.

## Data and source

The installed and source versions share their data folders. Uninstalling keeps
settings and signatures. To erase them, quit PDF Signer and delete the relevant
folder above yourself. This deletes the default signature library.

The matching AGPL-3.0 source is the commit shown on the Package run. The bundle
includes `LICENSE` and `THIRD_PARTY.md`. [PDF Signer source repository](https://github.com/aeygenson/pdf-signer)

Whiteout is a visual cover, not redaction. Close the app before updating or
uninstalling. Updating or uninstalling while it runs can race with its file
access, and opening the same file twice from Explorer can start two instances.
