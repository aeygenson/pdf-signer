from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget


class ScanView(QWidget):
    selection_changed = Signal()
    zoom_requested = Signal(float)

    def __init__(self) -> None:
        super().__init__()
        self.sheet = QImage()
        self.selection = QRectF()
        self.zoom = 1.
        self._start: QPointF | None = None
        self.setCursor(Qt.CursorShape.CrossCursor)

    def set_sheet(self, sheet: QImage) -> None:
        self.sheet = sheet
        self.reset_selection()

    def set_zoom(self, zoom: float) -> None:
        self.zoom = max(.1, min(4., zoom))
        self.setFixedSize((self.sheet.size() * self.zoom).expandedTo(QSize(1, 1)))
        self.update()

    def fit(self, size: QSize) -> None:
        if not self.sheet.isNull():
            self.set_zoom(min(size.width() / self.sheet.width(), size.height() / self.sheet.height()))

    def set_selection(self, rect: QRectF) -> None:
        self.selection = rect.normalized()
        self.update()
        self.selection_changed.emit()

    def reset_selection(self) -> None:
        self._start = None
        self.set_selection(QRectF())

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.scale(self.zoom, self.zoom)
        painter.drawImage(0, 0, self.sheet)
        if not self.selection.isEmpty():
            pen = QPen(self.palette().highlight().color(), 2)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawRect(self.selection)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._start = event.position() / self.zoom
            self.set_selection(QRectF(self._start, self._start))

    def mouseMoveEvent(self, event) -> None:
        if self._start is not None:
            self.set_selection(QRectF(self._start, event.position() / self.zoom))

    def mouseReleaseEvent(self, event) -> None:
        if self._start is not None and event.button() == Qt.MouseButton.LeftButton:
            start, self._start = self._start, None
            self.set_selection(QRectF(start, event.position() / self.zoom))

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier and event.angleDelta().y():
            self.zoom_requested.emit(1.25 if event.angleDelta().y() > 0 else .8)
            event.accept()
        else:
            event.ignore()
