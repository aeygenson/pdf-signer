from pathlib import Path

import pytest
from PySide6.QtWidgets import QFileDialog
from pytestqt.qtbot import QtBot
from test_editing_ui import Left, page_point

from pdf_signer.ui.main_window import MainWindow


def save_as(window: MainWindow, target: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Accept the chosen filename and exercise the Save As action."""
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *_args, **_kwargs: (str(target), "")
    )
    assert window.editing.saving.save_as()


def click_page(window: MainWindow, qtbot: QtBot, row: int, x: int, y: int) -> None:
    """Place the armed tool at a visible point in the page's display frame."""
    view = window.pages
    point = page_point(view, row, x, y)
    assert view.viewport().rect().contains(point)
    qtbot.mouseClick(view.viewport(), Left, pos=point)
