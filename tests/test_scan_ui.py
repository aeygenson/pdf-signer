from pathlib import Path

import pymupdf
import pytest
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QFileDialog, QPushButton, QWidget
from pytestqt.qtbot import QtBot
from scan_factory import RECTS, scanned_sheet

from pdf_signer.i18n import tr
from pdf_signer.library.store import Library
from pdf_signer.ui.library_dialog import LibraryDialog
from pdf_signer.ui.scan_dialog import ScanDialog


def test_manage_scan_drag_preview_and_repeat(  # noqa: PLR0915  # PY-DEF-2: Keep this existing integration scenario and its ordered assertions together.
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, qtbot: QtBot
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    sheet, _ = scanned_sheet()
    path = tmp_path / "sheet.png"
    assert sheet.save(str(path))
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", lambda *_args, **_kwargs: (str(path), "")
    )
    library = Library()
    manage = LibraryDialog(library)
    qtbot.addWidget(manage)
    manage.select_person(library.people()[1].id)
    dialogs: list[ScanDialog] = []

    def show(dialog: ScanDialog) -> None:
        dialogs.append(dialog)
        dialog.show()

    monkeypatch.setattr(ScanDialog, "exec", show)
    monkeypatch.setattr(ScanDialog, "deleteLater", lambda _dialog: None)
    button = next(
        b for b in manage.findChildren(QPushButton) if b.text() == tr("scan.title")
    )
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    (dialog,) = dialogs
    qtbot.addWidget(dialog)
    qtbot.waitUntil(dialog.isVisible)
    dialog.open_sheet()
    assert dialog.view.sheet.size() == sheet.size()
    assert not dialog.page.isVisible()
    assert not dialog.add_button.isEnabled()

    view = dialog.view
    rect = RECTS[0]
    start, end = (
        (rect.topLeft() * view.zoom).toPoint(),
        (rect.bottomRight() * view.zoom).toPoint(),
    )
    qtbot.mousePress(view, Qt.MouseButton.LeftButton, pos=start)
    qtbot.mouseMove(view, pos=end)
    qtbot.mouseRelease(view, Qt.MouseButton.LeftButton, pos=end)
    assert view.selection.x() == pytest.approx(rect.x(), abs=2)
    qtbot.waitUntil(dialog.add_button.isEnabled)
    before = dialog.white.image
    dialog.angle_slider.setValue(-8)
    assert dialog.angle.value() == -4
    qtbot.waitUntil(dialog.add_button.isEnabled)
    assert before != dialog.white.image
    cached, before = dialog._cut, dialog.white.image
    dialog.sensitivity.setValue(18)
    qtbot.waitUntil(dialog.add_button.isEnabled)
    assert dialog._cut is cached
    assert before != dialog.white.image
    for preview in (dialog.checkerboard, dialog.white):
        shot = preview.grab().toImage()
        assert shot.pixelColor(1, 1).red() == (221 if preview.checkerboard else 255)
        assert shot.pixelColor(11, 1).red() == 255
        assert any(
            shot.pixelColor(x, y).red() < 100
            for x in range(10, shot.width() - 10)
            for y in range(10, shot.height() - 10)
        )
    for i, rect in enumerate(RECTS[:3], 1):
        view.set_selection(rect)
        dialog.name.setText(f"Cut {i}")
        dialog.kind.button(i % 2).setChecked(True)
        qtbot.waitUntil(dialog.add_button.isEnabled)
        qtbot.mouseClick(dialog.add_button, Qt.MouseButton.LeftButton)
        assert dialog.isVisible()
        assert view.selection == rect
        assert dialog.count.text() == tr("scan.added", count=i)
    assert manage.items.count() == 3
    assert all(
        item.source == "scan" and item.person == library.people()[1].id
        for item in Library().items()
    )


def test_scan_page_change_and_failed_open_keeps_sheet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, qtbot: QtBot
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    pdf = tmp_path / "sheet.pdf"
    with pymupdf.open() as document:
        document.new_page(width=320, height=200)
        document.new_page(width=200, height=320)
        document.save(pdf)
    library = Library()
    dialog = ScanDialog(library, library.people()[0].id)
    qtbot.addWidget(dialog)
    dialog.show()
    selection = [str(pdf)]
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", lambda *_args, **_kwargs: (selection[0], "")
    )
    dialog.open_sheet()
    assert dialog.page.isVisible()
    assert dialog.page.maximum() == 2
    first = dialog.view.sheet
    dialog.view.set_selection(RECTS[0])
    dialog.page.setValue(2)
    assert dialog.view.sheet.width() == first.height()
    assert dialog.view.selection.isEmpty()
    errors: list[str] = []
    monkeypatch.setattr(dialog, "warn", errors.append)
    selection[0] = str(tmp_path / "missing.png")
    dialog.open_sheet()
    assert errors == ["scan.unreadable"]
    assert dialog.page.value() == 2
    assert dialog.view.sheet.width() == first.height()


def test_cut_signature_from_pdf_page_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, qtbot: QtBot
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    pdf = tmp_path / "signed.PDF"
    with pymupdf.open() as document:
        document.new_page(width=320, height=200)
        page = document.new_page(width=320, height=200)
        page.draw_polyline(
            [(55, 100), (90, 60), (105, 107), (145, 75), (190, 88)],
            color=(0.05, 0.12, 0.35),
            width=3,
        )
        document.save(pdf)
    library = Library()
    dialog = ScanDialog(library, library.people()[0].id)
    qtbot.addWidget(dialog)

    def select_file(
        _parent: QWidget, _title: str, _directory: str, filters: str, **_options: object
    ) -> tuple[str, str]:
        sources, images, documents, all_files = filters.split(";;")
        assert all(f"*.{ext}" in images for ext in ("bmp", "gif", "webp"))
        assert "*.pdf" in sources
        assert "*.pdf" in documents
        assert "*.pdf" not in images
        assert "(*)" in all_files
        return str(pdf), ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", select_file)
    dialog.open_sheet()
    dialog.page.setValue(2)
    dialog.view.set_selection(QRectF(125, 130, 440, 220))
    qtbot.waitUntil(dialog.add_button.isEnabled)
    dialog.add_item()
    (item,) = library.items()
    image = QImage.fromData(library.png_bytes(item.id))
    assert image.width() >= 600
    assert image.hasAlphaChannel()
    assert image.pixelColor(0, 0).alpha() == 0
