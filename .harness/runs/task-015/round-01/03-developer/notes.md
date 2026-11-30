# Task 015 developer notes

## Read

- Approved design `docs/design/task-015.md`, architect handoff and the 2026-11-30 human approval.
- Design item 10b, architecture and data paths, task 010 exclusions, source install instructions, Python rules, CI, and application file-open, settings and resource code.

## Changed

- Added shared PyInstaller configuration, icon rendering, association generators, resource and size checks, and the distribution signing hook. Build-only pins are in `pyproject.toml`.
- Added a per-user Windows x64 Inno installer, an Apple Silicon application bundle and disk image, and the Package workflow. Windows tests run the installer and uninstaller, check the association registry values and confirm the defaults are preserved. macOS tests copy the app out of the mounted image and also launch it through LaunchServices. Both CI jobs capture the packaged app on the native desktop.
- Added packaging tests and extended the quality gate to cover packaging scripts. Updated installation and source-run docs, architecture and third-party notices.

## Tool and bundle verification

- [PyInstaller 6.22.3](https://pypi.org/project/pyinstaller/6.22.3/), released 2026-09-12. Its installed metadata lists Python 3.14 and requires hooks-contrib >=2026.7. GPLv2-or-later with the bootloader exception.
- [pyinstaller-hooks-contrib 2026.10](https://pypi.org/project/pyinstaller-hooks-contrib/2026.10/), released 2026-11-10. Standard hooks GPL-2.0-or-later and runtime hooks Apache-2.0. Verified the PyInstaller QtSvg hook and the contrib PyMuPDF >=2.0 hook. PyMuPDF 2.2 also installs optional layout and OCR support. The Linux freeze initially included layout models, development headers and NumPy. The build now filters those data and unused modules and retains the Qt desktop and SVG plugins, PyMuPDF, Pillow, pillow-heif and their native libraries.
- Inno Setup 6.7.1 is the approved Chocolatey pin and was released 2026-02-17. The upstream revision history also lists later point releases. Verified [Russian.isl in the 6.7.1 source](https://github.com/jrsoftware/issrc/blob/is-6_7_1/Files/Languages/Russian.isl), and the compiler checks for the installed copy before freezing. [Inno Setup revision history](https://jrsoftware.org/files/is6-whatsnew.htm) [Inno Setup License](https://github.com/jrsoftware/issrc/blob/is-6_7_1/license.txt)

## Design conflicts settled

- `docs/design/task-015.md:142` specifies Inno `none`, while lines 188 and 229 require five named values to be present. Inno creates only the key with that type. Used the empty REG_SZ form supported by Explorer and kept uninstall scoped to our named value. [Inno registry directives](https://jrsoftware.org/ishelp/topic_registrysection.htm) [Microsoft Open With registration](https://learn.microsoft.com/en-us/windows/win32/shell/how-to-include-an-application-on-the-open-with-dialog-box)
- `docs/design/task-015.md:151` specifies macOS 13.0, while the pinned PySide6/Shiboken wheels target macOS 14 and Qt 6.12 officially supports 14.4 onward. The plist and install instructions use 14.4 to avoid claiming support where the bundled dependencies lack it. [Qt 6.12 supported platforms](https://doc.qt.io/qt-6.12/supported-platforms.html)
- PyInstaller 6.22.3 accepts the colon separator on both platforms and handles Windows drive letters separately. Pillow writes ICNS representations from 32 through 1024 pixels. Tests assert the sizes each native container contains.

## Ran locally

- Python 3.14 in a temporary venv with the pinned project, dev and freezer dependencies.
- `python -m pip wheel --no-deps --no-build-isolation --wheel-dir /tmp/pdf-task015-wheel .` built the project wheel.
- A Linux PyInstaller onedir probe using the shared build arguments verified resource layout. Trimming reduced the bundle from 365,419,818 to 266,713,051 bytes. The frozen app opened the sample PDF offscreen and wrote the isolated recent-files record. The Linux probe stopped the process after observing the record. Native graceful exit is checked by the package workflow.
- `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra` passed with 695 passed and 17 skipped in 147.22 seconds. The skips are native platform or desktop tests and two Linux network namespace tests. The quality gate passed Ruff lint and format and all three mypy platform views.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_packaging_bundle.py tests/test_packaging_metadata.py tests/test_code_quality.py tests/test_ci_screenshots.py` passed with 25 passed in 50.01 seconds after the Windows smoke helper's final changes. `git diff --check` passed.
- Initial gate failures identified Windows registry APIs visible only to Windows typeshed and Qt's mismatched `QImage.save` overload. The native registry accesses now sit inside explicit Windows branches and icon rendering uses `QImageWriter`. Icon tests cover Pillow's actual ICNS sizes.

## Pending verification

- Native builds, sizes, native graceful exit, Windows uninstall, macOS LaunchServices delivery, and screenshot uploads require the orchestrator's GitHub Actions run. No push was made from the developer workspace.
- Live checks remain for the browser-downloaded installer prompts, Finder and Explorer association UI, double-click after the user chooses a default, and normal uninstall.

## Noticed, not touched

- Linux sandbox cannot create the network namespace used by two existing isolation tests.
