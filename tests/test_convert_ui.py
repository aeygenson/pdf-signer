from pathlib import Path
from threading import Event

import pytest
from conftest import PdfFactory
from PySide6.QtCore import QMimeData, QPointF, Qt, QTimer, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QWidget,
)
from pytestqt.qtbot import QtBot
from test_editing_ui import Left, page_point
from test_editing_ui import editing_window as editing_window

from pdf_signer.core.convert import ConvertError
from pdf_signer.core.converter_find import Converter
from pdf_signer.core.overlay import Kind
from pdf_signer.i18n import tr
from pdf_signer.ui import convert_actions
from pdf_signer.ui.main_window import MainWindow


@pytest.fixture
def source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(convert_actions, "find_converter", lambda: Converter("unused"))
    path = tmp_path / "Договор.docx"
    path.write_bytes(b"original")
    return path


def _drop(window: MainWindow, path: Path) -> bool:
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path))])
    event = QDropEvent(
        QPointF(10, 10),
        Qt.DropAction.CopyAction,
        mime,
        Left,
        Qt.KeyboardModifier.NoModifier,
    )
    window.dropEvent(event)
    return event.isAccepted()


def _progress(window: MainWindow) -> QProgressDialog:
    dialog = window.findChild(QProgressDialog)
    assert dialog is not None
    assert dialog.isVisible()
    assert dialog.windowModality() == Qt.WindowModality.WindowModal
    return dialog


def _add_overlay(window: MainWindow, qtbot: QtBot) -> None:
    window.editing.tools.actions[Kind.CHECK].trigger()
    view = window.pages
    qtbot.mouseClick(view.viewport(), Left, pos=page_point(view, 0, 100, 100))
    assert not window.undo_stack.isClean()


def test_open_dialog_lists_office_types_and_opens_unsaved_document(
    editing_window: MainWindow,
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
    pdf_factory: PdfFactory,
    source: Path,
) -> None:
    window = editing_window
    data = pdf_factory(count=1).read_bytes()
    finish = Event()
    previous = window.document

    def convert(_path: Path, _cancel: Event) -> bytes:
        assert finish.wait(3)
        return data

    def choose(dialog: QFileDialog) -> int:
        documents, *_ = dialog.nameFilters()
        patterns = documents.partition("(")[2].removesuffix(")").split()
        assert {"*.pdf", "*.docx", "*.doc", "*.odt", "*.rtf"}.issubset(patterns)
        dialog.selectFile(str(source))
        return 1

    window.converting.convert = convert
    monkeypatch.setattr(QFileDialog, "exec", choose)
    try:
        window.actions["open"].trigger()
        assert source.name in _progress(window).labelText()
        assert window.document is previous
    finally:
        finish.set()
    qtbot.waitUntil(lambda: not window.converting.busy)
    document = window.document
    assert document is not None
    assert document is not previous
    assert document.path is None
    assert document.converted_from == source
    assert tr("untitled_from", source=source.name) in window.windowTitle()
    assert source.samefile(window.settings.recent_files[0])


@pytest.mark.parametrize("edited", [False, True], ids=["clean", "edited"])
def test_converted_save_offers_pdf_beside_source(
    editing_window: MainWindow,
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
    pdf_factory: PdfFactory,
    source: Path,
    *,
    edited: bool,
) -> None:
    window = editing_window
    data = pdf_factory(count=1).read_bytes()
    window.converting.convert = lambda _path, _cancel: data
    assert window.open_pdf(source)
    qtbot.waitUntil(lambda: not window.converting.busy)
    if edited:
        _add_overlay(window, qtbot)
    expected = (
        source.with_name(f"{source.stem}_signed.pdf")
        if edited
        else source.with_suffix(".pdf")
    )

    def choose(
        _parent: QWidget,
        _title: str,
        initial: str,
        _filters: str,
        **_options: object,
    ) -> tuple[str, str]:
        assert Path(initial) == expected
        return initial, ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
    assert window.editing.saving.save()
    assert expected.is_file()
    assert source.read_bytes() == b"original"


def test_cancel_ignores_late_success_and_keeps_previous_edits(
    editing_window: MainWindow,
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
    pdf_factory: PdfFactory,
    source: Path,
) -> None:
    window = editing_window
    previous = window.document
    _add_overlay(window, qtbot)
    history = window.undo_stack.index()
    data = pdf_factory(count=1).read_bytes()
    errors: list[str] = []
    monkeypatch.setattr(window, "_open_error", errors.append)
    worker_cancelled = Event()

    def convert(_path: Path, cancel: Event) -> bytes:
        assert cancel.wait(3)
        worker_cancelled.set()
        return data

    window.converting.convert = convert
    assert window.open_pdf(source)
    dialog = _progress(window)
    assert not window.open_pdf(source)
    button = dialog.findChild(QPushButton)
    assert button is not None
    qtbot.mouseClick(button, Left)
    assert not dialog.isVisible()
    qtbot.waitUntil(lambda: not window.converting.busy)
    assert worker_cancelled.is_set()
    assert window.document is previous
    assert window.undo_stack.index() == history
    assert not window.undo_stack.isClean()
    assert str(source) not in window.settings.recent_files
    assert not errors


def test_missing_converter_shows_install_command_without_launching_job(
    editing_window: MainWindow, monkeypatch: pytest.MonkeyPatch, source: Path
) -> None:
    window = editing_window
    previous = window.document
    monkeypatch.setattr(convert_actions, "find_converter", lambda: None)
    monkeypatch.setattr(window.converting, "convert", pytest.fail)
    messages: list[str] = []

    def show_error(box: QMessageBox) -> int:
        messages.append(box.text())
        return 0

    monkeypatch.setattr(QMessageBox, "exec", show_error)
    assert not window.open_pdf(source)
    assert len(messages) == 1
    assert "sudo apt install libreoffice-writer" in messages[0]
    assert window.findChild(QProgressDialog) is None
    assert window.document is previous


def test_failed_conversion_preserves_document_and_reports_error(
    editing_window: MainWindow,
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
    source: Path,
) -> None:
    window = editing_window
    previous = window.document
    errors: list[str] = []
    monkeypatch.setattr(window, "_open_error", errors.append)

    def convert(_path: Path, _cancel: Event) -> bytes:
        raise ConvertError("convert.failed")

    window.converting.convert = convert
    assert window.open_pdf(source)
    qtbot.waitUntil(lambda: bool(errors))
    assert errors == ["convert.failed"]
    assert not window.converting.busy
    assert window.document is previous
    assert str(source) not in window.settings.recent_files


def test_drop_and_recent_use_conversion(
    editing_window: MainWindow,
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
    pdf_factory: PdfFactory,
    source: Path,
) -> None:
    window = editing_window
    data = pdf_factory(count=1).read_bytes()
    window.converting.convert = lambda _path, _cancel: data
    errors: list[str] = []
    monkeypatch.setattr(window, "_open_error", errors.append)
    assert not _drop(window, source.with_suffix(".txt"))
    assert errors == ["error.invalid"]
    assert _drop(window, source)
    qtbot.waitUntil(lambda: not window.converting.busy)
    first = window.document
    assert first is not None
    assert first.converted_from == source
    action = next(
        item for item in window.recent_menu.actions() if item.text() == str(source)
    )
    action.trigger()
    assert window.converting.busy
    qtbot.waitUntil(lambda: not window.converting.busy)
    assert window.document is not None
    assert window.document is not first
    assert window.document.converted_from == source


def test_share_save_first_offers_save_as_and_uses_signed_name(
    editing_window: MainWindow,
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
    pdf_factory: PdfFactory,
    source: Path,
) -> None:
    window = editing_window
    data = pdf_factory(count=1).read_bytes()
    window.converting.convert = lambda _path, _cancel: data
    assert window.open_pdf(source)
    qtbot.waitUntil(lambda: not window.converting.busy)
    _add_overlay(window, qtbot)
    options: set[str] = set()
    target = source.with_name(f"{source.stem}_signed.pdf")

    def click_save_as() -> None:
        dialog = QApplication.activeModalWidget()
        if isinstance(dialog, QMessageBox):
            options.update(button.text() for button in dialog.buttons())
            default = dialog.defaultButton()
            if default is not None:
                default.click()
            else:
                dialog.reject()

    def choose(
        _parent: QWidget,
        _title: str,
        initial: str,
        _filters: str,
        **_options: object,
    ) -> tuple[str, str]:
        assert Path(initial) == target
        return initial, ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
    QTimer.singleShot(0, click_save_as)
    assert window.editing.sharing._save_first(None) == target
    assert options == {tr("share.save_as"), tr("share.cancel")}
    assert target.is_file()
