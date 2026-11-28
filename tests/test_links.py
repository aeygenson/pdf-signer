from html import unescape
from pathlib import Path

import pymupdf
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from pytestqt.qtbot import QtBot

from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow

ADDRESSES = (
    "http://example.com/path",
    "https://example.com/path?q=1&other=2",
    "mailto:person@example.com",
    "file:///tmp/local.pdf",
    "javascript:alert(1)",
)


@pytest.fixture
def linked_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "links.pdf"
    with pymupdf.open() as document:
        for _ in range(4):
            document.new_page(width=420, height=620)
        target = document[3].xref
        document.xref_set_key(
            document.pdf_catalog(), "Dests", f"<< /Appendix [{target} 0 R /Fit] >>"
        )
        for index in (0, 1):
            page = document[index]
            if index == 1:
                page.set_cropbox(pymupdf.Rect(20, 15, 400, 595))
            for row, address in enumerate(ADDRESSES):
                y = 40 + row * 30
                page.insert_link(
                    {
                        "kind": pymupdf.LINK_URI,
                        "uri": address,
                        "from": pymupdf.Rect(30, y, 160, y + 20),
                    }
                )
            page.insert_link(
                {
                    "kind": pymupdf.LINK_GOTO,
                    "page": 2,
                    "from": pymupdf.Rect(30, 190, 160, 210),
                }
            )
            page.insert_link(
                {
                    "kind": pymupdf.LINK_GOTO,
                    "page": -1,
                    "to": "Appendix",
                    "from": pymupdf.Rect(30, 220, 160, 240),
                }
            )
            page.insert_link(
                {
                    "kind": pymupdf.LINK_LAUNCH,
                    "file": "/tmp/local.pdf",  # noqa: S108  # PY-SEC-3: This literal is test data and is never opened.
                    "from": pymupdf.Rect(30, 250, 160, 270),
                }
            )
            page.insert_link(
                {
                    "kind": pymupdf.LINK_URI,
                    "uri": "https://example.com",
                    "from": pymupdf.Rect(30, 280, 160, 300),
                }
            )
            action = page.annot_xrefs()[-1][0]
            document.xref_set_key(action, "A", "<< /S /JavaScript /JS (void 0) >>")
            page.set_rotation(90 * index)
        document.save(path)
    return path


@pytest.mark.parametrize("page_index", [0, 1])
def test_click_pdf_links(
    qtbot: QtBot,
    linked_pdf: Path,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    page_index: int,
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    opened: list[str] = []

    def open_url(url: QUrl) -> bool:
        opened.append(url.toString())
        return True

    monkeypatch.setattr(QDesktopServices, "openUrl", open_url)
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    window.show()
    assert window.open_pdf(linked_pdf)
    view = window.pages
    view.zoom_by(1.25)
    page = view.pages[page_index]

    def position(row: int) -> QPoint:
        y = 50 + row * 30
        local = QPointF(580 - y, 80) if page_index else QPointF(80, y)
        scene = page.mapToScene(local)
        view.centerOn(scene)
        point = view.mapFromScene(scene)
        assert view.viewport().rect().contains(point)
        qtbot.mouseMove(view.viewport(), point + QPoint(1, 0))
        qtbot.mouseMove(view.viewport(), point)
        return point

    for row, address in enumerate(ADDRESSES[:3]):
        point = position(row)
        assert page.cursor().shape() == Qt.CursorShape.PointingHandCursor
        assert (
            unescape(page.toolTip().removeprefix("<qt>").removesuffix("</qt>"))
            == address
        )
        qtbot.mouseClick(view.viewport(), Qt.MouseButton.RightButton, pos=point)
        assert opened == list(ADDRESSES[:row])
        qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=point)
        assert opened == list(ADDRESSES[: row + 1])

    for row in (3, 4, 7, 8):
        window.statusBar().clearMessage()
        qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=position(row))
        assert window.statusBar().currentMessage() == "This PDF link is blocked."
        assert opened == list(ADDRESSES[:3])

    for row, target in ((5, 2), (6, 3)):
        qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=position(row))
        assert view.current_page == target
        assert opened == list(ADDRESSES[:3])
