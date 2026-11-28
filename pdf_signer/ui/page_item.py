from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QGraphicsObject, QStyleOptionGraphicsItem, QWidget

from ..i18n import tr


class PageItem(QGraphicsObject):
    def __init__(self, view: QWidget, index: int, width: float, height: float) -> None:
        super().__init__()
        self.view = view
        self.index = index
        self.rect = QRectF(0, 0, width, height)

    def boundingRect(self) -> QRectF:
        return self.rect

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem,
              widget: QWidget | None = None) -> None:
        painter.fillRect(self.rect, QColor("#000000" if self.view.dark else "#ffffff"))
        preview = self.view.renders.preview(self.index)
        if preview is not None:
            pixmap, target = preview
            painter.save()
            painter.setClipRect(self.rect)
            painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
            painter.restore()
            return
        if self.index in self.view.renders.failed:
            painter.setPen(QColor("#ffffff" if self.view.dark else "#222222"))
            painter.drawText(self.rect, Qt.AlignmentFlag.AlignCenter, tr("error.render"))
