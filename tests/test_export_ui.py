from pathlib import Path
from threading import current_thread, main_thread

import pymupdf
import pytest
from export_sample import export_sample
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox, QProgressDialog
from pytestqt.qtbot import QtBot

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.export.extract import Extractor
from pdf_signer.i18n import set_language, tr, translator
from pdf_signer.settings import Settings
from pdf_signer.ui.export_dialog import ExportDialog
from pdf_signer.ui.export_worker import ExportOutcome
from pdf_signer.ui.main_window import MainWindow


@pytest.fixture
def exporter(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> MainWindow:
    window = MainWindow(Settings())
    qtbot.addWidget(window)
    monkeypatch.setattr(ExportDialog, "exec", lambda _self: QDialog.DialogCode.Accepted)
    return window


def _choose(monkeypatch: pytest.MonkeyPatch, target: Path | None) -> None:
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *_args, **_kwargs: (str(target) if target is not None else "", ""),
    )


def test_file_menu_exports_without_changing_source(
    exporter: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    action = exporter.actions["export"]
    assert action in exporter.file_menu.actions()
    assert not action.isEnabled()
    source = tmp_path / "report.pdf"
    export_sample(source)
    assert exporter.open_pdf(source)
    assert action.isEnabled()
    document = exporter.document
    before = source.read_bytes(), source.stat().st_mtime_ns
    undo = exporter.undo_stack.index(), exporter.undo_stack.isClean()
    target = tmp_path / "result.pdf"
    _choose(monkeypatch, target)
    with qtbot.waitSignal(exporter.exporting.completed, timeout=5000) as received:
        action.trigger()
    assert received.args
    assert isinstance(received.args[0], ExportOutcome)
    assert received.args[0].result is not None
    assert target.with_suffix(".pdf.docx").is_file()
    assert not target.exists()
    assert (source.read_bytes(), source.stat().st_mtime_ns) == before
    assert exporter.document is document
    assert (exporter.undo_stack.index(), exporter.undo_stack.isClean()) == undo


@pytest.mark.parametrize("language", ["ru", "en"])
def test_scan_error_is_localized(
    exporter: MainWindow,
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    language: str,
) -> None:
    source = tmp_path / "scan.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        pixmap = pymupdf.Pixmap(pymupdf.csGRAY, (0, 0, 8, 8), 0)
        pixmap.clear_with(192)
        page.insert_image((10, 10, 400, 400), pixmap=pixmap)
        pdf.save(source)
    assert exporter.open_pdf(source)
    target = tmp_path / "scan.docx"
    _choose(monkeypatch, target)
    messages: list[str] = []

    def capture(box: QMessageBox) -> int:
        messages.append(box.text())
        return 0

    monkeypatch.setattr(QMessageBox, "exec", capture)
    previous = translator.language
    set_language(language)
    try:
        with qtbot.waitSignal(exporter.exporting.completed, timeout=5000):
            exporter.actions["export"].trigger()
        assert messages == [tr("export.no_text")]
        assert "OCRmyPDF" in messages[0]
        assert not target.exists()
    finally:
        set_language(previous)


def test_cancel_between_pages_closes_snapshot(
    exporter: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source = tmp_path / "long.pdf"
    with pymupdf.open() as pdf:
        for _ in range(3):
            pdf.new_page().insert_text((40, 40), "Enough characters for export")
        pdf.save(source)
    assert exporter.open_pdf(source)
    target = tmp_path / "cancelled.docx"
    _choose(monkeypatch, target)
    step = Extractor.step
    closed: list[Extractor] = []
    calls: list[Extractor] = []
    close = Extractor.close

    def recorded_close(extractor: Extractor) -> None:
        close(extractor)
        closed.append(extractor)

    def cancel() -> None:
        dialog = exporter.findChild(QProgressDialog)
        assert dialog is not None
        dialog.canceled.emit()

    def record(extractor: Extractor) -> bool:
        assert current_thread() is main_thread()
        calls.append(extractor)
        if len(calls) == 1:
            QTimer.singleShot(0, cancel)
        return step(extractor)

    monkeypatch.setattr(Extractor, "step", record)
    monkeypatch.setattr(Extractor, "close", recorded_close)
    with qtbot.waitSignal(exporter.exporting.completed, timeout=5000) as received:
        exporter.actions["export"].trigger()
        assert exporter.exporting.busy
        exporter.actions["export"].trigger()
    assert received.args
    assert received.args[0].cancelled
    assert calls == closed
    assert len(calls) == 1
    assert exporter.statusBar().currentMessage() == tr("export.cancelled")
    assert not target.exists()


def test_cancel_destination_does_not_start_export(
    exporter: MainWindow, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source = tmp_path / "sample.pdf"
    export_sample(source)
    assert exporter.open_pdf(source)
    _choose(monkeypatch, None)
    exporter.actions["export"].trigger()
    assert not exporter.exporting.busy
    assert list(tmp_path.glob("*.docx")) == []


def test_source_with_office_suffix_is_refused_by_export(
    exporter: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source = tmp_path / "source.docx"
    pdf_path = tmp_path / "source.pdf"
    export_sample(pdf_path)
    pdf_path.rename(source)
    # Load the PDF content directly, bypassing the office import extension dispatch.
    document = PdfDocument.open(source)
    exporter.set_document(document)
    before = source.read_bytes(), source.stat().st_mtime_ns
    _choose(monkeypatch, source)
    monkeypatch.setattr(QMessageBox, "exec", lambda _box: 0)
    with qtbot.waitSignal(exporter.exporting.completed, timeout=5000) as received:
        exporter.actions["export"].trigger()
    assert received.args
    assert received.args[0].error_key == "save.same_file"
    assert (source.read_bytes(), source.stat().st_mtime_ns) == before
