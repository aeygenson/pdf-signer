from pathlib import Path

import pymupdf
import pytest
from conftest import PdfFactory
from PySide6.QtCore import QEvent, QTimer, QUrl
from PySide6.QtGui import QFileOpenEvent
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot

from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow
from pdf_signer.ui.open_events import FileOpenFilter


@pytest.fixture
def window(qtbot: QtBot) -> MainWindow:
    widget = MainWindow(Settings(language="en"))
    qtbot.addWidget(widget)
    return widget


def test_open_event_queued_until_attach(
    qapp: QApplication, qtbot: QtBot, window: MainWindow, pdf_factory: PdfFactory
) -> None:
    source = pdf_factory()
    events = FileOpenFilter()
    qapp.installEventFilter(events)
    try:
        assert qapp.sendEvent(qapp, QFileOpenEvent(str(source)))
        assert window.document is None
        events.attach(window)
        qtbot.waitUntil(lambda: window.document is not None)
        assert window.settings.recent_files == [str(source)]
    finally:
        qapp.removeEventFilter(events)


def test_file_open_filter_defers_and_bounds_requests(
    qapp: QApplication,
    qtbot: QtBot,
    window: MainWindow,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[Path] = []
    errors: list[str] = []

    def open_pdf(path: Path) -> bool:
        requests.append(path)
        return False

    monkeypatch.setattr(window, "open_pdf", open_pdf)
    monkeypatch.setattr(window, "_open_error", errors.append)
    events = FileOpenFilter()
    qapp.installEventFilter(events)
    try:
        assert not events.eventFilter(qapp, QEvent(QEvent.Type.Show))
        assert qapp.sendEvent(qapp, QFileOpenEvent(QUrl("https://example.test/a.pdf")))
        for name in ("bad.txt", "first.PDF", *(f"{i}.docx" for i in range(8))):
            assert qapp.sendEvent(qapp, QFileOpenEvent(name))
        assert not requests
        assert not errors
        events.attach(window)
        qtbot.waitUntil(lambda: len(requests) == 7 and len(errors) == 1)
        assert requests == [Path("first.PDF"), *(Path(f"{i}.docx") for i in range(6))]
        assert errors == ["error.invalid"]
        assert qapp.sendEvent(qapp, QFileOpenEvent("later.docx"))
        assert qapp.sendEvent(qapp, QFileOpenEvent("later.txt"))
        assert len(requests) == 7
        assert len(errors) == 1
        qtbot.waitUntil(lambda: len(requests) == 8 and len(errors) == 2)
        assert requests[-1] == Path("later.docx")
        assert errors[-1] == "error.invalid"
    finally:
        qapp.removeEventFilter(events)


def test_file_open_waits_for_save_confirmation(
    qapp: QApplication, qtbot: QtBot, window: MainWindow, pdf_factory: PdfFactory
) -> None:
    original = pdf_factory("original.pdf", count=2)
    incoming = pdf_factory("incoming.pdf", count=1)
    assert window.open_pdf(original)
    document = window.document
    observed = []
    events = FileOpenFilter()
    events.attach(window)

    def accept_overwrite() -> None:
        observed.append(window.document)
        dialog = qapp.activeModalWidget()
        assert isinstance(dialog, QMessageBox)
        dialog.button(QMessageBox.StandardButton.Yes).click()

    def request_open() -> None:
        qapp.sendEvent(qapp, QFileOpenEvent(str(incoming)))
        QTimer.singleShot(100, accept_overwrite)

    qapp.installEventFilter(events)
    try:
        QTimer.singleShot(0, request_open)
        assert window.editing.saving.save()
        assert observed == [document]
        with pymupdf.open(original) as saved:
            assert saved.page_count == 2
        qtbot.waitUntil(
            lambda: window.document is not None and window.document.path == incoming
        )
    finally:
        qapp.removeEventFilter(events)
