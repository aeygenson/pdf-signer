"""Capture and validate light and dark screenshots on a CI runner."""

import argparse
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Final

import pymupdf
from ci_screenshots_copy import capture_copy
from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu

from pdf_signer.i18n import tr
from pdf_signer.library.hand_fonts import FONTS
from pdf_signer.library.model import INITIALS, SIGNATURE
from pdf_signer.library.render_typed import render_typed
from pdf_signer.ui.export_dialog import ExportDialog
from pdf_signer.ui.library_dialog import LibraryDialog

if TYPE_CHECKING:
    from pdf_signer.ui.main_window import MainWindow

_PNG: Final = b"\x89PNG\r\n\x1a\n"
_CAPTURE_WINDOWS: Final = """
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$bounds = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bitmap = [System.Drawing.Bitmap]::new($bounds.Width, $bounds.Height)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
try {
    $graphics.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
    $bitmap.Save($env:PDF_SIGNER_SCREENSHOT, [System.Drawing.Imaging.ImageFormat]::Png)
} finally {
    $graphics.Dispose()
    $bitmap.Dispose()
}
"""


def validate_png(path: Path, minimum_width: int) -> QImage:
    """Load a screenshot and reject invalid, undersized, or blank captures."""
    with path.open("rb") as stream:
        if stream.read(len(_PNG)) != _PNG:
            raise ValueError(f"{path.name}: invalid PNG signature")
    image = QImage(str(path))
    if image.isNull() or image.width() < minimum_width:
        raise ValueError(
            f"{path.name}: image unreadable or narrower than {minimum_width}px"
        )
    colors = {
        image.pixel(x, y)
        for x in range(0, image.width(), max(1, image.width() // 80))
        for y in range(0, image.height(), max(1, image.height() // 80))
    }
    if len(colors) < 8:
        raise ValueError(f"{path.name}: fewer than eight sampled colors")
    return image


def sample_pdf(path: Path) -> None:
    font = (
        Path(__file__).resolve().parents[1]
        / "pdf_signer/resources/fonts/DejaVuSans.ttf"
    )
    with pymupdf.open() as document:
        for number in range(1, 4):
            page = document.new_page(width=420, height=620)
            page.insert_text(
                (48, 72),
                f"Signing sample / Документ {number}",
                fontsize=16,
                fontname="DejaVu",
                fontfile=str(font),
            )
        document.save(path)


def capture_desktop(platform: str, path: Path) -> None:
    env = os.environ.copy()
    if platform == "windows":
        powershell = (
            Path(env["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        )
        argv = [
            str(powershell),
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            _CAPTURE_WINDOWS,
        ]
        env["PDF_SIGNER_SCREENSHOT"] = str(path.resolve())
    else:
        argv = ["/usr/sbin/screencapture", "-x", str(path.resolve())]
    try:
        subprocess.run(argv, env=env, shell=False, timeout=30, check=True)  # noqa: S603  # PY-SEC-2: Fixed programs and script, path passed separately.
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError(f"{path.name}: desktop capture failed") from error


def _capture_share_menu(window: MainWindow, path: Path, platform: str) -> None:
    window.editing.sharing.start()
    for _ in range(200):
        for menu in window.findChildren(QMenu):
            if not menu.isVisible():
                continue
            labels = {action.text() for action in menu.actions()}
            if tr("share.copy_file") in labels:
                try:
                    if (
                        platform in ("windows", "cocoa")
                        and tr("share.show_in_folder") not in labels
                    ):
                        raise ValueError(f"{path.name}: Show in folder is missing")
                    if not menu.grab().save(str(path), "PNG"):
                        raise ValueError(f"{path.name}: Share menu could not be saved")
                finally:
                    menu.close()
                validate_png(path, 64)
                return
        QTest.qWait(50)
    raise ValueError(f"{path.name}: Share menu did not open")


def _capture_library(window: MainWindow, path: Path) -> None:
    dialog = LibraryDialog(window.editing.library, window)
    try:
        dialog.show()
        QTest.qWait(100)
        if not dialog.grab().save(str(path), "PNG"):
            raise ValueError(f"{path.name}: Library dialog could not be saved")
    finally:
        dialog.close()
        dialog.deleteLater()
    validate_png(path, 600)


def _capture_theme(
    app: QApplication, window: MainWindow, out: Path, platform: str
) -> tuple[int, int, int]:
    theme = window.settings.theme
    window.apply_settings()
    window.activateWindow()
    QTest.qWait(500)
    menu = window.file_menu
    for name, widget in (
        ("main", window),
        ("toolbar", window.toolbar),
        ("menu", menu),
    ):
        path = out / f"{name}-{theme}.png"
        if widget is menu:
            menu.popup(window.mapToGlobal(QPoint(24, 40)))
            for _ in range(20):
                if menu.isVisible():
                    break
                QTest.qWait(50)
            if not menu.isVisible():
                raise ValueError(f"{path.name}: File menu did not open")
            QTest.qWait(100)
        if not widget.grab().save(str(path), "PNG"):
            raise ValueError(f"{path.name}: widget capture could not be saved")
    menu.close()
    if platform in ("windows", "offscreen", "cocoa"):
        _capture_share_menu(window, out / f"share-{theme}.png", platform)
    window.activateWindow()
    QTest.qWait(500)
    desktop = out / f"desktop-{theme}.png"
    if platform == "offscreen":
        if not app.primaryScreen().grabWindow(0).save(str(desktop), "PNG"):
            raise ValueError(f"{desktop.name}: Qt screen capture could not be saved")
    else:
        capture_desktop(platform, desktop)
    validate_png(desktop, 600)
    _capture_library(window, out / f"library-{theme}.png")
    _capture_export(window, out / f"export-dialog-{theme}.png")
    capture_copy(window, out, theme)
    for name in ("text-selection", "area-tool"):
        validate_png(out / f"{name}-{theme}.png", 600)
    validate_png(out / f"menu-{theme}.png", 200)
    main = validate_png(out / f"main-{theme}.png", 600)
    toolbar = validate_png(out / f"toolbar-{theme}.png", 200)
    return (
        main.pixel(1, main.height() - 2),
        toolbar.pixel(toolbar.width() // 2, toolbar.height() - 3),
        window.palette().window().color().lightness(),
    )


def _capture_export(window: MainWindow, path: Path) -> None:
    dialog = ExportDialog(window)
    try:
        dialog.show()
        QTest.qWait(100)
        if not dialog.grab().save(str(path), "PNG"):
            raise ValueError(f"{path.name}: Export dialog could not be saved")
    finally:
        dialog.close()
        dialog.deleteLater()
    validate_png(path, 400)


def _capture(app: QApplication, platform: str, out: Path, profile: Path) -> int:
    # Import the application after isolating all profile directories.
    import pdf_signer.app  # noqa: PLC0415  # PY-IMP-5: Isolate the home first.
    import pdf_signer.settings  # noqa: PLC0415  # PY-IMP-5: Isolate the home first.

    source = profile / "sample.pdf"
    sample_pdf(source)
    window = pdf_signer.app.create_window(
        app, pdf_signer.settings.Settings(language="en", theme="light")
    )
    try:
        for kind, label in ((SIGNATURE, "Alex Morgan"), (INITIALS, "AM")):
            png = render_typed(label, FONTS[0], "black")
            if png is None:
                raise ValueError("Sample signature could not be rendered")
            window.editing.library.add_item(
                "p_me", kind, png, label=label, source="typed"
            )
        if not window.open_pdf(source):
            raise ValueError("sample PDF could not be opened")
        for _ in range(400):
            if 0 in window.pages.renders.cache:
                break
            QTest.qWait(50)
        else:
            sys.stderr.write("first page not rendered\n")
            return 3
        light_main, light_toolbar, lightness = _capture_theme(
            app, window, out, platform
        )
        window.settings.theme = "dark"
        dark_main, dark_toolbar, darkness = _capture_theme(app, window, out, platform)
        if light_main == dark_main or darkness >= lightness:
            raise ValueError("main-dark.png: window background did not darken")
        if light_toolbar == dark_toolbar:
            raise ValueError("toolbar-dark.png: toolbar background did not change")
    finally:
        window.close()
    return 0


def main() -> int:
    """Capture screenshots in the requested directory and return the exit status."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--expect-platform", required=True, choices=("windows", "cocoa", "offscreen")
    )
    args = parser.parse_args()
    platform: str = args.expect_platform
    out: Path = args.out
    if platform == "offscreen":
        os.environ["QT_QPA_PLATFORM"] = platform
    try:
        out.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory() as directory:
            profile = Path(directory).resolve()
            for variable in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
                os.environ[variable] = str(profile)
            for variable in ("XDG_CONFIG_HOME", "XDG_DATA_HOME"):
                os.environ.pop(variable, None)
            app = QApplication(sys.argv[:1])
            if app.platformName() != platform:
                sys.stderr.write(
                    f"expected Qt platform {platform}, got {app.platformName()}\n"
                )
                return 2
            return _capture(app, platform, out, profile)
    except (OSError, ValueError) as error:
        sys.stderr.write(f"{error}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
