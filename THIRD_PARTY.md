# Third-party licences

| Component | Version | Licence |
| --- | --- | --- |
| Python | 3.14 | Python Software Foundation License |
| PySide6 Essentials and Shiboken6 | 6.12.0 | LGPL-3.0, GPL-2.0 or GPL-3.0 |
| PyMuPDF | 2.2 | AGPL-3.0 |
| python-docx | 1.2.0 | MIT |
| openpyxl | 3.1.5 | MIT |
| lxml | 6.2.1 | BSD-3-Clause |
| et-xmlfile | 2.0.0 | MIT |
| typing-extensions | 4.16.0 | PSF-2.0 |
| [Pillow](https://github.com/python-pillow/Pillow/tree/13.0.0) | 13.0.0 | MIT-CMU |
| [pillow-heif source](https://github.com/bigcat88/pillow_heif) | 1.9.0 | BSD-3-Clause |
| [pyobjc-core](https://pypi.org/project/pyobjc-core/13.1/) (macOS) | 13.1 | MIT |
| [pyobjc-framework-Cocoa](https://pypi.org/project/pyobjc-framework-Cocoa/13.1/) (macOS) | 13.1 | MIT |
| [libheif](https://github.com/strukturag/libheif/tree/v1.23.7), bundled in the pillow-heif wheel | 1.23.7 | LGPL-3.0 |
| [libde265](https://github.com/strukturag/libde265/tree/v1.1.3), bundled in the pillow-heif wheel | 1.1.3 | LGPL-3.0 |
| [x265](https://github.com/Multicorewareinc/x265/tree/4.3), bundled in the pillow-heif wheel | 4.3 | GPL-2.0-or-later |
| [libavif](https://github.com/AOMediaCodec/libavif/tree/v1.4.2), bundled in the Pillow manylinux x86-64 wheel | 1.4.2 | BSD-2-Clause |
| setuptools | 82.0.1 | MIT |
| pytest | 9.0.2 | MIT |
| pytest-qt | 4.5.0 | MIT |
| DejaVu Sans | 2.37 | Bitstream Vera licence, DejaVu changes in the public domain |

The pillow-heif wheel's `LICENSES_bundled.txt` lists x265 as GPLv2. The upstream
[x265 4.3 source header](https://github.com/Multicorewareinc/x265/blob/4.3/source/x265.h#L6-L9)
grants GPL version 2 or later. The later-version option permits GPLv3 terms
alongside this project's AGPLv3 terms. The wheel's notice lists licences for
platform-specific bundled libraries as well.

Each handwriting font includes its original `OFL.txt`.

The installer build uses these tools alongside the app's AGPL-3.0 licence.
Inno Setup builds the separate Windows installer. PyInstaller's bootloader
exception permits distribution of the frozen app under its own licence.

| Build tool | Version | Licence |
| --- | --- | --- |
| [PyInstaller](https://pypi.org/project/pyinstaller/6.22.3/) | 6.22.3 | GPLv2-or-later with the bootloader exception |
| [pyinstaller-hooks-contrib](https://pypi.org/project/pyinstaller-hooks-contrib/2026.10/) | 2026.10 | GPL-2.0-or-later (standard hooks), Apache-2.0 (runtime hooks) |
| altgraph | 0.17.5 | MIT |
| macholib (macOS) | 1.16.4 | MIT |
| packaging | 26.4 | Apache-2.0 or BSD-2-Clause |
| pefile (Windows) | 2024.8.26 | MIT |
| pywin32-ctypes (Windows) | 0.2.3 | BSD-3-Clause |
| [Inno Setup](https://github.com/jrsoftware/issrc/blob/is-6_7_1/license.txt) (Windows build tool) | 6.7.1 | Inno Setup License |

| Family | File | Google Fonts source | Licence | Reserved font name | Russian Cyrillic |
| --- | --- | --- | --- | --- | --- |
| Marck Script | `MarckScript-Regular.ttf` | [marckscript](https://github.com/google/fonts/tree/main/ofl/marckscript) | SIL OFL 1.1 | Marck Script | Yes |
| Bad Script | `BadScript-Regular.ttf` | [badscript](https://github.com/google/fonts/tree/main/ofl/badscript) | SIL OFL 1.1 | | Yes |
| Caveat | `Caveat[wght].ttf` | [caveat](https://github.com/google/fonts/tree/main/ofl/caveat) | SIL OFL 1.1 | | Yes |
| Great Vibes | `GreatVibes-Regular.ttf` | [greatvibes](https://github.com/google/fonts/tree/main/ofl/greatvibes) | SIL OFL 1.1 | | Yes |
| Dancing Script | `DancingScript[wght].ttf` | [dancingscript](https://github.com/google/fonts/tree/main/ofl/dancingscript) | SIL OFL 1.1 | Dancing Script | No |
| Allura | `Allura-Regular.ttf` | [allura](https://github.com/google/fonts/tree/main/ofl/allura) | SIL OFL 1.1 | | No |
| Alex Brush | `AlexBrush-Regular.ttf` | [alexbrush](https://github.com/google/fonts/tree/main/ofl/alexbrush) | SIL OFL 1.1 | | No |
| Sacramento | `Sacramento-Regular.ttf` | [sacramento](https://github.com/google/fonts/tree/main/ofl/sacramento) | SIL OFL 1.1 | Sacramento | No |
