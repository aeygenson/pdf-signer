import pytest
from conftest import PdfFactory
from PySide6.QtGui import QFileOpenEvent, QKeySequence
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from pdf_signer.app import create_window
from pdf_signer.settings import Settings
from pdf_signer.ui.open_events import FileOpenFilter


@pytest.mark.real_desktop
def test_native_window_opens_file_event_and_has_open_shortcut(
    qapp: QApplication, qtbot: QtBot, pdf_factory: PdfFactory
) -> None:
    assert qapp.platformName() in {"windows", "cocoa"}
    events = FileOpenFilter()
    qapp.installEventFilter(events)
    try:
        window = create_window(qapp, Settings(language="en"))
        qtbot.addWidget(window)
        events.attach(window)
        assert window.isVisible()
        assert window.width() > 0
        assert window.height() > 0
        source = pdf_factory()
        assert qapp.sendEvent(qapp, QFileOpenEvent(str(source)))
        qtbot.waitUntil(lambda: 0 in window.pages.renders.cache, timeout=10000)
        assert window.document is not None
        assert window.document.path == source
        bindings = QKeySequence.keyBindings(QKeySequence.StandardKey.Open)
        assert bindings
        assert bindings[0] in window.actions["open"].shortcuts()
    finally:
        qapp.removeEventFilter(events)
