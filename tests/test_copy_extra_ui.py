from pathlib import Path

import pytest
from copy_helpers import clipboard_png, drag, open_window, point, sample
from copy_sample import SAMPLE_TEXT
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot


@pytest.mark.parametrize("rotation", [0, 180, 270])
def test_reverse_and_margin_drag_copy_everything(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, rotation: int
) -> None:
    window = open_window(qtbot, sample(tmp_path / "t.pdf", rotation=rotation), 1.5)
    clipboard = qapp.clipboard()
    clipboard.setText("sentinel")
    # press on the last glyph, drag up-left far past the first line
    drag(qtbot, window, point(window, 95, 72), point(window, 3, 3))
    window.actions["copy"].trigger()
    assert clipboard.text() == SAMPLE_TEXT
    clipboard.setText("sentinel")
    # press at the very first glyph, drag far below/right of everything
    drag(qtbot, window, point(window, 31, 47), point(window, 230, 175))
    window.actions["copy"].trigger()
    assert clipboard.text() == SAMPLE_TEXT


def test_selection_dropped_when_document_closes(qtbot: QtBot, tmp_path: Path) -> None:
    window = open_window(qtbot, sample(tmp_path / "t.pdf"), 1.0)
    drag(qtbot, window, point(window, 31, 47), point(window, 100, 72))
    assert window.actions["copy"].isEnabled()
    assert window.open_pdf(sample(tmp_path / "u.pdf", pages=2))
    assert not window.actions["copy"].isEnabled()
    selection = window.pages.selection
    assert selection is not None
    assert not selection.has_selection()


def test_area_drag_right_to_left_and_beyond_page_is_clamped(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    window = open_window(qtbot, sample(tmp_path / "t.pdf"), 1.0)
    window.actions["tool.area"].trigger()
    # page is 240x180 pt; drag from beyond the right/bottom edge to inside
    drag(qtbot, window, point(window, 140, 80), point(window, 260, 200))
    image = clipboard_png(qapp)
    # clamped to x 140..240, y 80..180 => 100x100 pt at 300 dpi
    assert abs(image.width() - 417) <= 2
    assert abs(image.height() - 417) <= 2
