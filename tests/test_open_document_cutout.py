import pymupdf
import pytest
from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QFileDialog, QPushButton

from pdf_signer.core.document import PdfDocument
from pdf_signer.i18n import tr
from pdf_signer.library.scan_source import OpenDocumentSheet, ScanError
from pdf_signer.settings import Settings
from pdf_signer.ui.library_dialog import LibraryDialog
from pdf_signer.ui.main_window import MainWindow
from pdf_signer.ui.scan_dialog import ScanDialog
from scan_factory import scanned_sheet


def test_cut_from_open_encrypted_document(tmp_path, qtbot, monkeypatch):
    for name in ("HOME", "XDG_DATA_HOME", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(name, str(tmp_path))
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    window.resize(1100, 650)
    window.show()
    menu = window.editing.signature_menu
    library = window.editing.library
    key = "scan.from_document"
    manages, scans = [], []

    def show(dialog, collection):
        qtbot.addWidget(dialog)
        collection.append(dialog)
        dialog.show()

    monkeypatch.setattr(LibraryDialog, "exec", lambda dialog: show(dialog, manages))
    monkeypatch.setattr(ScanDialog, "exec", lambda dialog: show(dialog, scans))
    monkeypatch.setattr(LibraryDialog, "deleteLater", lambda dialog: None)
    monkeypatch.setattr(ScanDialog, "deleteLater", lambda dialog: None)

    def action():
        return next(action for action in menu.menu.actions() if action.text() == tr(key))

    def button(dialog):
        return next(button for button in dialog.findChildren(QPushButton) if button.text() == tr(key))

    assert not action().isEnabled()
    menu.manage()
    manage = manages.pop()
    assert not button(manage).isEnabled()
    manage.close()

    path = tmp_path / "encrypted.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=400, height=280)
        page.draw_polyline([(55, 100), (90, 60), (105, 107), (145, 75), (230, 88)], width=3)
        page = pdf.new_page(width=400, height=280)
        sheet, _ = scanned_sheet()
        buffer = QBuffer()
        assert buffer.open(QIODevice.OpenModeFlag.WriteOnly) and sheet.save(buffer, "PNG")
        page.insert_image(page.rect, stream=bytes(buffer.data()), keep_proportion=False)
        page.set_rotation(90)
        pdf.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="cutout", owner_pw="owner")
    document = PdfDocument.open(path, "cutout")
    window.set_document(document)
    window.pages.zoom_by(2)
    window.pages.verticalScrollBar().setValue(window.pages.verticalScrollBar().maximum())
    assert window.pages.current_page == 1

    def unexpected(*args, **kwargs):
        raise AssertionError("The cutout must use the live PDF without opening a file or writing a copy")

    monkeypatch.setattr(QFileDialog, "getOpenFileName", unexpected)
    monkeypatch.setattr(PdfDocument, "open", unexpected)
    monkeypatch.setattr(pymupdf, "open", unexpected)
    monkeypatch.setattr(document, "export_bytes", unexpected)
    monkeypatch.setattr(pymupdf.Document, "save", unexpected)
    monkeypatch.setattr(pymupdf.Document, "tobytes", unexpected)
    assert action().isEnabled()
    action().trigger()
    dialog, = scans
    assert dialog.page.value() == 2 and dialog.page.maximum() == 2
    assert dialog.view.sheet.height() > dialog.view.sheet.width()

    def cut(display_rect):
        width, height = document.geometry(dialog.page.value() - 1).display_size
        sx, sy = dialog.view.sheet.width() / width, dialog.view.sheet.height() / height
        x, y, w, h = display_rect
        dialog.view.set_selection(QRectF(x * sx, y * sy, w * sx, h * sy))
        qtbot.waitUntil(dialog.add_button.isEnabled)
        dialog.add_item()
        image = QImage.fromData(library.png_bytes(library.items()[-1].id))
        assert image.hasAlphaChannel() and image.width() >= 600
        assert image.pixelColor(0, 0).alpha() == 0
        return image

    dialog.page.setValue(1)
    assert dialog.view.sheet.width() > dialog.view.sheet.height()
    image = cut((35, 40, 230, 90))
    assert 720 <= image.width() <= 760 and 185 <= image.height() <= 240
    dialog.close()
    menu.manage()
    manage, = manages
    manage.select_person(library.people()[1].id)
    assert button(manage).isEnabled()
    qtbot.mouseClick(button(manage), Qt.MouseButton.LeftButton)
    dialog = scans[-1]
    assert dialog.page.value() == 2
    image = cut((155, 15, 110, 170))
    assert image.height() > image.width()
    assert library.items()[-1].person == library.people()[1].id


def test_large_selection_refused_before_pdf_render(tmp_path, monkeypatch):
    path = tmp_path / "poster.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page(width=2400, height=2400)
        pdf.save(path)
    document = PdfDocument.open(path)
    try:
        source = OpenDocumentSheet(document)
        preview = source.preview(0)

        def unexpected(*args, **kwargs):
            pytest.fail("An oversized selection reached the PDF renderer")

        monkeypatch.setattr(document, "render", unexpected)
        with pytest.raises(ScanError, match="scan.too_large"):
            source.selection(0, QRectF(preview.rect()))
    finally:
        document.close()
