"""Display a scan and track a rectangular ink selection."""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QImage, QMouseEvent, QPainter, QPaintEvent, QPen, QWheelEvent
from PySide6.QtWidgets import QWidget


class ScanView(QWidget):
    """Keep the selection in source coordinates while the view zooms."""

    selection_changed = Signal()
    zoom_requested = Signal(float)

    def __init__(self) -> None:
        """Initialize the view with an empty sheet and selection."""
        super().__init__()
        self.sheet = QImage()
        self.selection = QRectF()
        self.zoom = 1.0
        self._start: QPointF | None = None
        self.setCursor(Qt.CursorShape.CrossCursor)

    def set_sheet(self, sheet: QImage) -> None:
        """Show a new source sheet and clear the selection."""
        self.sheet = sheet
        self.reset_selection()

    def set_zoom(self, zoom: float) -> None:
        """Clamp the zoom and resize the widget to match the sheet."""
        self.zoom = max(0.1, min(4.0, zoom))
        self.setFixedSize((self.sheet.size() * self.zoom).expandedTo(QSize(1, 1)))
        self.update()

    def fit(self, size: QSize) -> None:
        """Fit the sheet inside the available viewport."""
        if not self.sheet.isNull():
            self.set_zoom(
                min(
                    size.width() / self.sheet.width(),
                    size.height() / self.sheet.height(),
                )
            )

    def set_selection(self, rect: QRectF) -> None:
        """Normalize the selection and notify listeners."""
        self.selection = rect.normalized()
        self.update()
        self.selection_changed.emit()

    def reset_selection(self) -> None:
        """Clear the selection and cancel any drag."""
        self._start = None
        self.set_selection(QRectF())

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Draw the sheet and its selection outline."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.scale(self.zoom, self.zoom)
        painter.drawImage(0, 0, self.sheet)
        if not self.selection.isEmpty():
            pen = QPen(self.palette().highlight().color(), 2)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawRect(self.selection)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Start selecting at the clicked source point."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._start = event.position() / self.zoom
            self.set_selection(QRectF(self._start, self._start))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Update the selection during a drag."""
        if self._start is not None:
            self.set_selection(QRectF(self._start, event.position() / self.zoom))

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Commit the dragged rectangle when the left button is released."""
        if self._start is not None and event.button() == Qt.MouseButton.LeftButton:
            start, self._start = self._start, None
            self.set_selection(QRectF(start, event.position() / self.zoom))

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Request zoom for Control-wheel and leave scrolling to the parent."""
        if (
            event.modifiers() & Qt.KeyboardModifier.ControlModifier
            and event.angleDelta().y()
        ):
            self.zoom_requested.emit(1.25 if event.angleDelta().y() > 0 else 0.8)
            event.accept()
        else:
            event.ignore()
