from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QGraphicsObject, QGraphicsSceneHoverEvent, QGraphicsSceneMouseEvent,
    QStyleOptionGraphicsItem, QWidget,
)

from ..i18n import tr
from .page_links import PageLinks

if TYPE_CHECKING:
    from .page_view import PageView


class PageItem(QGraphicsObject):
    def __init__(self, view: "PageView", index: int, width: float, height: float) -> None:
        super().__init__()
        self.view = view
        self.index = index
        self.rect = QRectF(0, 0, width, height)
        self.links = PageLinks(view, index)
        self.pressed_link = None
        self.setAcceptHoverEvents(True)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)

    def hoverMoveEvent(self, event: QGraphicsSceneHoverEvent) -> None:
        link = self.links.at(event.pos())
        if link is None:
            self.unsetCursor()
            self.setToolTip("")
        else:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setToolTip(self.links.tooltip(link))

    def hoverLeaveEvent(self, event: QGraphicsSceneHoverEvent) -> None:
        self.unsetCursor()
        self.setToolTip("")

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        self.pressed_link = self.links.at(event.pos())
        event.setAccepted(self.pressed_link is not None)

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        link, self.pressed_link = self.pressed_link, None
        if link is not None and self.rect.contains(event.pos()) and self.links.at(event.pos()) is link:
            self.links.activate(link)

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
