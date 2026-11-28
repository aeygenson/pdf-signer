from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeyEvent
from PySide6.QtWidgets import QGraphicsTextItem

from ..core.overlay import COLORS
from .overlay_items import OverlayGraphic


class TextEditor(QGraphicsTextItem):
    def __init__(self, graphic: OverlayGraphic, finish: Callable[[bool], None]) -> None:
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

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.finish(False)
        elif (event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
              and event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.finish(True)
        else:
            super().keyPressEvent(event)
            return
        event.accept()
