from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

PixmapRole = Qt.ItemDataRole.UserRole + 1
CurrentRole = Qt.ItemDataRole.UserRole + 2
TOP_PADDING = 4


class ThumbnailDelegate(QStyledItemDelegate):
    def __init__(self, view) -> None:
        super().__init__(view)
        self.view = view

    def row_height(self) -> int:
        return self.view.iconSize().width() + self.view.fontMetrics().height() + 12

    def sizeHint(self, option, index) -> QSize:
        return QSize(self.view.viewport().width(), self.row_height())

    def paint(self, painter, option, index) -> None:
        painter.save()
        painter.setClipRect(option.rect)
        cell = QRectF(option.rect)
        palette = option.palette
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        if selected:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(palette.highlight())
            painter.drawRoundedRect(cell.adjusted(1, 1, -1, -1), 5, 5)
        edge = self.view.iconSize().width()
        box = QRectF(cell.center().x() - edge / 2, cell.top() + TOP_PADDING, edge, edge)
        pixmap = index.data(PixmapRole)
        image = box
        if pixmap is not None and not pixmap.isNull():
            size = pixmap.deviceIndependentSize()
            size *= min(1, edge / max(size.width(), size.height()))
            image = QRectF(box.topLeft(), size)
            image.moveCenter(box.center())
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(image, pixmap, QRectF(pixmap.rect()))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(palette.mid().color())
        painter.drawRect(image)
        if index.data(CurrentRole):
            painter.setPen(QPen(palette.highlight().color(), 2))
            painter.drawRect(box.adjusted(-1, -1, 1, 1))
        label = QRectF(cell.left(), box.bottom() + 3, cell.width(), option.fontMetrics.height())
        painter.setFont(option.font)
        painter.setPen((palette.highlightedText() if selected else palette.text()).color())
        text = option.fontMetrics.elidedText(index.data(), Qt.TextElideMode.ElideRight, int(cell.width()))
        painter.drawText(label, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, text)
        painter.restore()
