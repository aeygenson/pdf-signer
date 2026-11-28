"""Handle overlay drag updates and editing shortcuts."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent

from pdf_signer.core.undo import RemoveItems

from .overlay_geometry import bounded, frame_box, in_frame, resize
from .overlay_items import corners

if TYPE_CHECKING:
    from .overlay_interaction import OverlayInteraction


def move_overlay_drag(interaction: OverlayInteraction, event: QMouseEvent) -> bool:
    """Update the displayed overlay during a drag or resize."""
    if interaction.whiteout:
        return True
    if not interaction.drag:
        return False
    graphic, old, origin, corner = interaction.drag
    page = graphic.parentItem()
    geometry = graphic.geometry
    frame = old.frame(geometry)
    scene_pos = interaction.view.mapToScene(event.position().toPoint())
    start = QPointF(
        *frame.to_display(*geometry.to_canonical(*page.mapFromScene(origin).toTuple()))
    )
    point = QPointF(
        *frame.to_display(
            *geometry.to_canonical(*page.mapFromScene(scene_pos).toTuple())
        )
    )
    if point == start:
        new = old
    elif corner is None:
        rect = bounded(
            frame_box(old, frame).translated(point - start), *frame.display_size
        )
        new = in_frame(old, frame, rect) if rect is not None else old
    else:
        anchor = corners(frame_box(old, frame))[corner]
        new = resize(old, frame, anchor + point - start, corner)
    graphic.update_item(new)
    return True


def handle_overlay_key(interaction: OverlayInteraction, event: QKeyEvent) -> bool:
    """Dispatch signature shortcuts and cancel or delete overlay edits."""
    if interaction.editor:
        return False
    if interaction.signatures.hotkey(event):
        return True
    if event.key() == Qt.Key.Key_Escape:
        if interaction.drag:
            graphic, old, _, _ = interaction.drag
            graphic.update_item(old)
        interaction.drag = interaction.whiteout = None
        interaction.tools.clear_tool()
        interaction.select(None)
        return True
    if event.key() == Qt.Key.Key_Delete and interaction.selected():
        interaction.stack.push(
            RemoveItems(
                interaction.model,
                [graphic.item.id for graphic in interaction.selected()],
            )
        )
        interaction.tools.sync_selection()
        return True
    return False
