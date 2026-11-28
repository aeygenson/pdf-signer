from pathlib import Path
from typing import NoReturn

import pymupdf
import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget
from pytestqt.qtbot import QtBot
from test_editing_ui import Button, Left, page_point
from test_editing_ui import editing_window as editing_window

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.overlay import Kind
from pdf_signer.core.save import SaveError
from pdf_signer.ui.main_window import MainWindow


def test_save_as_and_prompts(
    editing_window: MainWindow,
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    window = editing_window
    assert window.document is not None
    original = window.document.path
    assert original is not None
    before = original.read_bytes()
    target = tmp_path / "result.pdf"
    assert not window.actions["save"].isEnabled()
    window.editing.tools.actions[Kind.CHECK].trigger()
    qtbot.mouseClick(
        window.pages.viewport(), Left, pos=page_point(window.pages, 0, 100, 100)
    )
    assert window.actions["save"].isEnabled()
    assert "*" in window.windowTitle()
    answers = iter([Button.Cancel, Button.Cancel, Button.Cancel])
    monkeypatch.setattr(QMessageBox, "question", lambda *_args: next(answers))
    assert not window.close()
    assert not window.open_pdf(tmp_path / "another.pdf")
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(tmp_path / "another.pdf"))])
    event = QDropEvent(
        QPointF(10, 10),
        Qt.DropAction.CopyAction,
        mime,
        Left,
        Qt.KeyboardModifier.NoModifier,
    )
    window.dropEvent(event)
    assert window.document.path == original
    assert not window.undo_stack.isClean()
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *_a, **_kw: (str(target), "")
    )
    window.actions["save.as"].trigger()
    assert window.document.path == target
    assert window.undo_stack.isClean()
    assert original.read_bytes() == before
    with pymupdf.open(target) as pdf:
        assert pdf[0].get_drawings()
    assert "*" not in window.windowTitle()
    assert not window.actions["save"].isEnabled()


def test_save_failure_leaves_edits_and_existing_target(
    editing_window: MainWindow,
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    window = editing_window
    view = window.pages
    window.editing.tools.actions[Kind.CHECK].trigger()
    qtbot.mouseClick(view.viewport(), Left, pos=page_point(view, 0, 100, 120))
    document = window.document
    (item,) = view.editing_overlay.model.items()
    target = tmp_path / "existing.pdf"
    target.write_bytes(b"existing")
    before = set(tmp_path.iterdir())
    errors: list[str] = []
    monkeypatch.setattr(window, "_open_error", errors.append)
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *_a, **_kw: (str(target), "")
    )
    with monkeypatch.context() as patch:

        def fail(*_args: object, **_kwargs: object) -> NoReturn:
            raise SaveError("save.failed")

        patch.setattr("pdf_signer.ui.save_actions.bake", fail)
        assert not window.editing.saving.save_as()
    assert errors == ["save.failed"]
    assert set(tmp_path.iterdir()) == before
    assert target.read_bytes() == b"existing"
    assert view.editing_overlay.model.get(item.id) == item
    assert window.document is document
    assert not window.undo_stack.isClean()
    assert window.editing.saving.save_as()
    assert window.undo_stack.isClean()
    assert window.document is not None
    assert window.document.path == target


def test_save_without_source_uses_save_as(
    editing_window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = editing_window
    pdf = pymupdf.open()
    pdf.new_page()
    document = PdfDocument(pdf)
    document.suggested_path = tmp_path / "converted.pdf"
    window.set_document(document)
    requested = []

    def choose(
        _parent: QWidget, _title: str, initial: str, _filters: str, **_options: object
    ) -> tuple[str, str]:
        requested.append(initial)
        return initial, ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
    assert window.actions["save"].isEnabled()
    assert window.editing.saving.save()
    assert requested == [str(document.suggested_path)]
    assert window.document is not None
    assert window.document.path == document.suggested_path
