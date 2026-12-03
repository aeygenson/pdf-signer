"""Capture the text selection and the active area rubber band."""

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

if TYPE_CHECKING:
    from pdf_signer.ui.main_window import MainWindow


def capture_copy(window: MainWindow, out: Path, theme: str) -> None:
    """Drive real pointer gestures and capture each copy mode."""
    view = window.pages
    page = view.pages[0]
    viewport = view.viewport()
    left = Qt.MouseButton.LeftButton
    view.go_to(0)
    start = view.mapFromScene(page.mapToScene(QPointF(47, 67)))
    end = view.mapFromScene(page.mapToScene(QPointF(280, 68)))
    QTest.mousePress(viewport, left, pos=start)
    QTest.mouseMove(viewport, pos=end)
    QTest.mouseRelease(viewport, left, pos=end)
    if not window.editing.selection.has_selection():
        raise ValueError("Could not select screenshot text")
    _save(window, out / f"text-selection-{theme}.png")

    window.actions["tool.area"].trigger()
    start = view.mapFromScene(page.mapToScene(QPointF(39, 47)))
    end = view.mapFromScene(page.mapToScene(QPointF(300, 145)))
    QTest.mousePress(viewport, left, pos=start)
    try:
        QTest.mouseMove(viewport, pos=end)
        if view.area is None or view.area.drag is None:
            raise ValueError("Could not select screenshot area")
        _save(window, out / f"area-tool-{theme}.png")
    finally:
        QTest.keyClick(viewport, Qt.Key.Key_Escape)
        QTest.mouseRelease(viewport, left, pos=end)


def _save(window: MainWindow, path: Path) -> None:
    QTest.qWait(100)
    if not window.grab().save(str(path), "PNG"):
        raise ValueError(f"{path.name}: copy screenshot could not be saved")
