from pathlib import Path

import pymupdf
from copy_sample import insert_lines
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot

from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow

LEFT = Qt.MouseButton.LeftButton
CTRL = Qt.KeyboardModifier.ControlModifier
KEY = Qt.Key


def sample(
    path: Path,
    *,
    rotation: int = 0,
    pages: int = 1,
    scan: bool = False,
    linked: bool = False,
) -> Path:
    with pymupdf.open() as pdf:
        for _ in range(pages):
            page = pdf.new_page(width=240, height=180)
            if scan:
                image = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.IRect(0, 0, 60, 70), 0)
                image.clear_with(0)
                page.insert_image(pymupdf.Rect(10, 10, 70, 80), pixmap=image)
            else:
                insert_lines(page)
            page.set_rotation(rotation)
        if linked:
            pdf[0].insert_link(
                {
                    "kind": pymupdf.LINK_GOTO,
                    "from": pymupdf.Rect(26, 35, 100, 56),
                    "page": 1,
                }
            )
        pdf.save(path)
    return path


def open_window(
    qtbot: QtBot, path: Path, zoom: float, *, language: str = "en"
) -> MainWindow:
    window = MainWindow(Settings(language=language))
    qtbot.addWidget(window)
    window.resize(1100, 860)
    window.show()
    assert window.open_pdf(path)
    window.pages.zoom_by(zoom / window.pages.zoom)
    window.pages.go_to(0)
    window.activateWindow()
    window.pages.setFocus()
    qtbot.waitUntil(window.pages.hasFocus)
    return window


def point(
    window: MainWindow, x: float, y: float, *, index: int = 0, canonical: bool = True
) -> QPoint:
    view = window.pages
    document = view.document
    assert document is not None
    if canonical:
        x, y = document.geometry(index).to_display(x, y)
    return view.mapFromScene(view.pages[index].mapToScene(QPointF(x, y)))


def drag(qtbot: QtBot, window: MainWindow, start: QPoint, end: QPoint) -> None:
    viewport = window.pages.viewport()
    qtbot.mousePress(viewport, LEFT, pos=start)
    qtbot.mouseMove(viewport, pos=end)
    qtbot.mouseRelease(viewport, LEFT, pos=end)


def clipboard_png(app: QApplication) -> QImage:
    mime = app.clipboard().mimeData()
    assert mime is not None
    assert mime.hasImage()
    data = mime.data("image/png")
    assert bytes(data.data()).startswith(b"\x89PNG\r\n\x1a\n")
    result = QImage.fromData(data)
    assert not result.isNull()
    return result


def discard_dialog(*_args: object) -> QMessageBox.StandardButton:
    return QMessageBox.StandardButton.Discard
