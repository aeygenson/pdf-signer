"""Edit a text overlay within the PDF graphics scene."""

from typing import Protocol

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeyEvent
from PySide6.QtWidgets import QGraphicsTextItem

from pdf_signer.core.overlay import COLORS

from .overlay_items import OverlayGraphic


class FinishText(Protocol):
    """Complete a text draft and report whether it finished."""

    def __call__(self, *, commit: bool) -> bool:
        """Commit or cancel the pending draft."""
        ...


class TextEditor(QGraphicsTextItem):
    """Handle text editing keys for an overlay draft."""

    def __init__(self, graphic: OverlayGraphic, finish: FinishText) -> None:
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
            self.finish(commit=False)
        elif (
            event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
            and event.modifiers() & Qt.KeyboardModifier.ControlModifier
        ):
            self.finish(commit=True)
        else:
            super().keyPressEvent(event)
            return
        event.accept()
