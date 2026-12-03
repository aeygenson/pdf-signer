from pathlib import Path
from unittest.mock import patch

import pytest
from copy_helpers import KEY, LEFT, discard_dialog, open_window, point, sample
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox
from pytestqt.qtbot import QtBot

from pdf_signer.core import document
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.pagetext import read_page_text
from pdf_signer.core.undo import AddItem


def test_cache_survives_escape_and_is_dropped_on_close(
    qtbot: QtBot, tmp_path: Path
) -> None:
    window = open_window(qtbot, sample(tmp_path / "a.pdf"), 1.0)
    viewport = window.pages.viewport()
    pos = point(window, 46, 47)
    with patch.object(document, "read_page_text", wraps=read_page_text) as read:
        qtbot.mousePress(viewport, LEFT, pos=pos)
        qtbot.mouseRelease(viewport, LEFT, pos=pos)
        qtbot.keyClick(window.pages, KEY.Key_Escape)
        qtbot.mousePress(viewport, LEFT, pos=pos)
        qtbot.mouseRelease(viewport, LEFT, pos=pos)
        assert read.call_count == 1
        assert window.open_pdf(sample(tmp_path / "b.pdf"))
        window.pages.go_to(0)
        qtbot.mousePress(viewport, LEFT, pos=point(window, 46, 47))
        qtbot.mouseRelease(viewport, LEFT, pos=point(window, 46, 47))
        assert read.call_count == 2


def test_hover_over_overlay_does_not_extract_or_show_ibeam(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(QMessageBox, "question", discard_dialog)
    window = open_window(qtbot, sample(tmp_path / "h.pdf"), 2.0)
    item = OverlayItem(1, Kind.CHECK, 0, (25, 34, 82, 57))
    window.undo_stack.push(AddItem(window.pages.editing_overlay.model, item))
    viewport = window.pages.viewport()
    with patch.object(document, "read_page_text", wraps=read_page_text) as read:
        qtbot.mouseMove(viewport, pos=point(window, 46, 47))
        qtbot.wait(50)
        assert read.call_count == 0
        assert viewport.cursor().shape() != Qt.CursorShape.IBeamCursor
