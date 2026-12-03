"""Route page view gestures in tool, overlay, form and text priority order."""

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QContextMenuEvent, QKeyEvent, QMouseEvent

from .copy_actions import build_context_menu
from .overlay_items import CornerHandle, OverlayGraphic

if TYPE_CHECKING:
    from .page_view import PageView


def text_mode(view: PageView) -> bool:
    """Return whether a page text gesture can start."""
    overlay = view.overlay
    return (
        overlay is not None
        and overlay.tools.kind is None
        and not overlay.tools.area
        and overlay.editor is None
        and (view.forms is None or view.forms.editor is None)
    )


def _area_armed(view: PageView) -> bool:
    return view.overlay is not None and view.overlay.tools.area


def route_press(view: PageView, event: QMouseEvent) -> bool:
    """Offer a press to area, overlay, form and text controllers."""
    left = event.button() == Qt.MouseButton.LeftButton
    if left:
        if view.area and _area_armed(view):
            view.area.press(event)
            return True
        if view.selection:
            view.selection.clear()
    if view.overlay and view.overlay.press(event):
        if view.forms:
            view.forms.finish()
        return True
    if view.forms and view.forms.press(event):
        return True
    if left and view.selection and text_mode(view):
        view.selection.press(event)
    return False


def route_move(view: PageView, event: QMouseEvent) -> bool:
    """Move the active gesture, if any."""
    if view.area and _area_armed(view):
        view.area.move(event)
        return True
    return bool(
        (view.overlay and view.overlay.move(event))
        or (view.selection and view.selection.move(event))
    )


def route_release(view: PageView, event: QMouseEvent) -> bool:
    """Finish the active gesture, if any."""
    if event.button() != Qt.MouseButton.LeftButton:
        return False
    if view.area and _area_armed(view):
        view.area.release(event)
        return True
    return bool(
        (view.overlay and view.overlay.release(event))
        or (view.selection and view.selection.release(event))
    )


def route_double_click(view: PageView, event: QMouseEvent) -> bool:
    """Edit the clicked overlay or select a page word."""
    if event.button() == Qt.MouseButton.LeftButton and view.area and _area_armed(view):
        view.area.press(event)
        return True
    if view.overlay and view.overlay.double_click(event):
        return True
    return bool(
        event.button() == Qt.MouseButton.LeftButton
        and view.selection
        and text_mode(view)
        and not any(
            isinstance(item, (OverlayGraphic, CornerHandle))
            for item in view.items(event.position().toPoint())
        )
        and view.selection.double_click(event)
    )


def route_key(view: PageView, event: QKeyEvent) -> bool:
    """Clear selection on Escape and offer keys to existing editors."""
    if event.key() == Qt.Key.Key_Escape:
        if view.area:
            view.area.cancel()
        if view.selection:
            view.selection.clear()
    return bool(
        (view.forms and view.forms.key(event))
        or (view.overlay and view.overlay.key(event))
    )


def route_context(view: PageView, event: QContextMenuEvent) -> bool:
    """Open the shared page actions when a text editor does not own the event."""
    if (
        view.selection is None
        or (view.overlay and view.overlay.editor)
        or (view.forms and view.forms.editor)
    ):
        return False
    menu = build_context_menu(view.selection.window)
    menu.exec(event.globalPos())
    menu.deleteLater()
    return True
