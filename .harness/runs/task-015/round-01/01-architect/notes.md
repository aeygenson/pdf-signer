# task-015 architect notes (round 1)

Design: `docs/design/task-015.md` (new). I changed no other file. I did not run the code or CI. I read the project, `ci.yml`, `app.py`, `paths.py`, `open_events.py`, `ci_screenshots.py`, and the task-010 design.

## Main decision
- **PyInstaller** (onedir, windowed) for both systems. **Inno Setup 6** for the Windows installer. On macOS, `hdiutil` and `codesign --sign -` (ad-hoc) are built in, so there is no extra tool. Icons are generated from the existing SVG with Qt and Pillow.
- The file association comes from one table in `packaging/doctypes.py`. It generates the Windows `HKCU` `OpenWithProgids` entries and the macOS `CFBundleDocumentTypes` with `LSHandlerRank=Alternate`, so the app is never the default. Roles: Editor for `.pdf`, Viewer for the documents.
- **No change in `pdf_signer/`.** The `__file__`-based resource lookup works unchanged inside the bundle. The data paths do not depend on the program location, so they stay the same.
- **CI:** a new `package.yml` builds both on `windows-2025` and `macos-15`. It smoke-tests the built app (open a sample PDF, screenshot, exit code 0). The Windows job also installs and uninstalls silently and checks the registry. The macOS job mounts the `.dmg` and tests a copy of the app.
- The signing step is skipped unless secrets are set, and fails loudly if reached before it is implemented.
- Linux is unchanged. I state this explicitly in the design.

## Questions for the user (new tools, so approval is needed before the developer starts)
1. Approve **PyInstaller** (GPL-2.0-or-later with a bootloader exception, so output may be AGPL) and `pyinstaller-hooks-contrib`, pinned, as a build-only extra `build` in `pyproject.toml`? Recommended: **yes**. Briefcase and Nuitka are rejected in the design.
2. Approve **Inno Setup 6** (Inno Setup licence, build tool only), installed on the runner with `choco install innosetup --version <pin>`? Recommended: **yes**. This is the same route as LibreOffice today.
3. **I could not verify Python 3.14 support or the sizes.** I have no network in this step, so the version, date and size claims are from memory and estimates. The design makes this the developer's Step 1 gate: check PyPI, record versions and dates, and stop with `needs_human` if 3.14 is unsupported. The size figures are estimates, and CI fails above 450 MB. Recommended: **accept this gate**. If you or the orchestrator can check PyInstaller's 3.14 support first, that is better.
4. Minor: the macOS bundle id is a placeholder (`app.pdfsigner.PDFSigner`). Keep it, or give me the id you want.

## Open items
- First CI run will likely need a fix round (hidden imports and Qt plugins). The orchestrator reads that run.
- Live checks for the user are in the design's table: Finder/Explorer double-click after "Open with", Gatekeeper and SmartScreen, uninstall.
