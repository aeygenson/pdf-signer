"""Fit and zoom the PDF viewport around a fixed point."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint
from PySide6.QtGui import QTransform

if TYPE_CHECKING:
    from .page_view import PageView


def fit(view: PageView, mode: str, anchor: QPoint | None = None) -> None:
    """Adjust zoom to the requested fitting mode."""
    view.mode = mode
    if not view.document or mode == "custom":
        return
    width = view.sceneRect().width()
    view_width = view.maximumViewportSize().width()
    factor = (view_width - 2) / width
    if mode == "fit_page":
        width, height = view.document.geometry(view.current_page).display_size
        factor = min(
            (view_width - 2) / (width + 24),
            (view.viewport().height() - 2) / (height + 24),
        )
    _set_zoom(
        view, factor, anchor if anchor is not None else view.viewport().rect().center()
    )


def zoom_by(view: PageView, factor: float, cursor: QPoint | None = None) -> None:
    """Scale the current zoom around a viewport point."""
    if view.document:
        view.mode = "custom"
        _set_zoom(
            view,
            view.zoom * factor,
            cursor if cursor is not None else view.viewport().rect().center(),
        )


def _set_zoom(view: PageView, factor: float, cursor: QPoint) -> None:
    old = view.mapToScene(cursor)
    zoom = min(8.0, max(0.1, factor))
    if 8.0 - zoom < 1e-9:
        zoom = 8.0
    if abs(zoom - view.zoom) < 1e-9:
        return
    view.zoom = zoom
    view.zoom_delay.start()
    view.renders.failed.clear()
    view.setTransform(QTransform.fromScale(zoom, zoom))
    delta = view.mapFromScene(old) - cursor
    for bar, amount in (
        (view.horizontalScrollBar(), delta.x()),
        (view.verticalScrollBar(), delta.y()),
    ):
        bar.setValue(bar.value() + amount)
    view.zoom_changed.emit(view.zoom)
    view.viewport_changed()
