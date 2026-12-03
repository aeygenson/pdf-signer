from math import ceil
from pathlib import Path

import pymupdf
import pytest
from copy_helpers import (
    KEY,
    LEFT,
    clipboard_png,
    discard_dialog,
    drag,
    open_window,
    point,
    sample,
)
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot

from pdf_signer.core import area
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.undo import AddItem
from pdf_signer.i18n import tr


@pytest.mark.parametrize("zoom", [0.5, 3.0])
def test_area_drag_png_dimensions(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, zoom: float
) -> None:
    window = open_window(qtbot, sample(tmp_path / "region.pdf"), zoom)
    start, end = point(window, 20, 20), point(window, 100, 80)
    action = window.actions["tool.area"]
    action.trigger()
    drag(qtbot, window, start, end)
    image = clipboard_png(qapp)
    assert abs(image.width() - ceil(80 * 300 / 72)) <= 1
    assert abs(image.height() - ceil(60 * 300 / 72)) <= 1
    assert not action.isChecked()
    assert window.undo_stack.isClean()


def test_area_composites_unsaved_overlays_on_rotated_dark_preview(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(QMessageBox, "question", discard_dialog)
    window = open_window(
        qtbot, sample(tmp_path / "overlays.pdf", scan=True, rotation=90), 1
    )
    window.toggle_dark_pages(enabled=True)
    overlay = window.pages.editing_overlay
    for item in (
        OverlayItem(1, Kind.WHITEOUT, 0, (20, 20, 45, 45), turn=90),
        OverlayItem(2, Kind.CROSS, 0, (80, 20, 110, 50), turn=90),
    ):
        window.undo_stack.push(AddItem(overlay.model, item))
    overlay.select(overlay.graphics[2])
    window.actions["tool.area"].trigger()
    drag(
        qtbot,
        window,
        point(window, 85, 0, canonical=False),
        point(window, 180, 120, canonical=False),
    )
    image = clipboard_png(qapp)

    def lightness(x: int, y: int) -> int:
        # The selected rectangle starts at display (85, 0).
        return image.pixelColor(
            round((x - 85) * 300 / 72), round(y * 300 / 72)
        ).lightness()

    assert lightness(120, 25) == 0  # Original black rectangle.
    assert lightness(150, 29) == 255  # Whiteout makes this part of the rectangle white.
    assert lightness(105, 95) == 255  # Dark preview leaves the clipboard paper white.
    assert lightness(145, 95) < 50  # Centre of unsaved cross.
    assert lightness(145, 80) == 255  # No blue selected-overlay border.
    assert window.undo_stack.index() == 2


def test_huge_page_copy_stays_within_caps(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "large.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page(width=14400, height=14400)
        pdf.save(path)
    window = open_window(qtbot, path, 0.1)
    monkeypatch.setattr(area, "MAX_PIXELS", 50_000)
    tool = window.pages.area
    assert tool is not None
    assert tool.copy_area(0, (123, 321, 14123, 14234))
    image = clipboard_png(qapp)
    assert image.width() * image.height() <= area.MAX_PIXELS
    assert max(image.width(), image.height()) <= area.MAX_EDGE
    assert window.statusBar().currentMessage() == tr(
        "area.copied_capped", width=image.width(), height=image.height(), dpi=1
    )


def test_area_small_exclusive_and_escape(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    window = open_window(qtbot, sample(tmp_path / "cancel.pdf"), 1)
    view = window.pages
    clip = qapp.clipboard()
    clip.setText("sentinel")
    area_action = window.actions["tool.area"]
    whiteout = window.actions["tool.whiteout"]
    qtbot.keyClick(
        view.viewport(),
        KEY.Key_C,
        Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
    )
    assert area_action.isChecked()
    drag(qtbot, window, point(window, 20, 20), point(window, 22, 22))
    assert window.statusBar().currentMessage() == tr("area.too_small")
    assert area_action.isChecked()
    whiteout.trigger()
    assert whiteout.isChecked()
    assert not area_action.isChecked()
    area_action.trigger()
    assert area_action.isChecked()
    assert not whiteout.isChecked()
    qtbot.mousePress(view.viewport(), LEFT, pos=point(window, 20, 20))
    qtbot.mouseMove(view.viewport(), pos=point(window, 90, 90))
    qtbot.keyClick(view.viewport(), KEY.Key_Escape)
    qtbot.mouseRelease(view.viewport(), LEFT, pos=point(window, 90, 90))
    assert not area_action.isChecked()
    assert view.area is not None
    assert view.area.drag is None
    assert clip.text() == "sentinel"


def test_area_arming_commits_open_text_draft(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(QMessageBox, "question", discard_dialog)
    window = open_window(qtbot, sample(tmp_path / "draft.pdf"), 1)
    view = window.pages
    window.actions["tool.text"].trigger()
    qtbot.mouseClick(view.viewport(), LEFT, pos=point(window, 40, 115))
    assert view.editing_overlay.editor is not None
    qtbot.keyClicks(view.viewport(), "Draft")
    window.actions["tool.area"].trigger()
    assert view.editing_overlay.editor is None
    assert window.undo_stack.index() == 1
    drag(qtbot, window, point(window, 30, 90), point(window, 110, 145))
    image = clipboard_png(qapp)
    assert any(
        image.pixelColor(x, y).lightness() < 50
        for x in range(image.width())
        for y in range(image.height())
    )


def test_area_render_failure_keeps_clipboard(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = open_window(qtbot, sample(tmp_path / "failure.pdf"), 1)
    qtbot.waitUntil(lambda: 0 in window.pages.renders.cache)
    document = window.document
    assert document is not None

    def fail(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("render failed")

    monkeypatch.setattr(document, "render", fail)
    qapp.clipboard().setText("sentinel")
    window.actions["tool.area"].trigger()
    drag(qtbot, window, point(window, 20, 20), point(window, 100, 100))
    assert qapp.clipboard().text() == "sentinel"
    assert window.statusBar().currentMessage() == tr("area.failed")


def test_area_outside_native_coordinates_keeps_clipboard(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    window = open_window(qtbot, sample(tmp_path / "native-limit.pdf"), 1)
    qapp.clipboard().setText("sentinel")
    tool = window.pages.area
    assert tool is not None
    assert not tool.copy_area(0, (1e10, 10, 1e10 + 15, 30))
    assert qapp.clipboard().text() == "sentinel"
    assert window.statusBar().currentMessage() == tr("area.failed")
