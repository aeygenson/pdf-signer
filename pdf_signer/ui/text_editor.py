"""Edit a text overlay within the PDF graphics scene."""

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeyEvent
from PySide6.QtWidgets import QGraphicsTextItem

from pdf_signer.core.overlay import COLORS

from .overlay_items import OverlayGraphic


class TextEditor(QGraphicsTextItem):
    """Handle text editing keys for an overlay draft."""

    def __init__(self, graphic: OverlayGraphic, finish: Callable[[bool], bool]) -> None:
        """Set up the graphics text editor for the supplied draft."""
        super().__init__(graphic.item.text, graphic)
        self.finish = finish
        self.setFont(graphic.font)
        self.setScale(graphic.item.size / 100)
        self.document().setDocumentMargin(0)
        self.document().setUndoRedoEnabled(True)
        self.setDefaultTextColor(QColor.fromRgbF(*COLORS[graphic.item.color]))
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)
        self.setZValue(41)
        cursor = self.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.setTextCursor(cursor)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Commit or cancel the edit for the corresponding key."""
        if event.key() == Qt.Key.Key_Escape:
            self.finish(False)  # noqa: FBT003  # PY-DEF-3: The existing completion callback takes a positional flag.
        elif (
            event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
            and event.modifiers() & Qt.KeyboardModifier.ControlModifier
        ):
            self.finish(True)  # noqa: FBT003  # PY-DEF-3: The existing completion callback takes a positional flag.
        else:
            super().keyPressEvent(event)
            return
        event.accept()
