"""Draw and position editable graphics over PDF pages."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QTransform,
)
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsRectItem,
    QStyleOptionGraphicsItem,
    QWidget,
)

from pdf_signer.core.fonts import ASCENT, overlay_font_path, text_width
from pdf_signer.core.geometry import PageGeometry
from pdf_signer.core.overlay import (
    COLORS,
    MARK_PATHS,
    TEXT_KINDS,
    Kind,
    OverlayItem,
    line_height,
)


def overlay_font() -> QFont:
    """Load the bundled overlay font at its drawing reference size."""
    font_id = QFontDatabase.addApplicationFont(str(overlay_font_path()))
    font = QFont(QFontDatabase.applicationFontFamilies(font_id)[0])
    font.setPixelSize(100)
    font.setStyleStrategy(QFont.StyleStrategy.NoFontMerging)
    return font


def corners(rect: QRectF) -> tuple[QPointF, ...]:
    """Return the rectangle corners in handle order."""
    return rect.topLeft(), rect.topRight(), rect.bottomRight(), rect.bottomLeft()


class CornerHandle(QGraphicsRectItem):
    """Mark a draggable corner at constant screen size."""

    def __init__(self, owner: OverlayGraphic, page: QGraphicsItem) -> None:
        """Create a corner handle belonging to the supplied overlay."""
        super().__init__(-4, -4, 8, 8, page)
        self.owner = owner
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        self.setBrush(QColor("#ffffff"))
        self.setPen(QPen(QColor("#2878bd"), 0))
        self.setZValue(40)


class OverlayGraphic(QGraphicsItem):
    """Paint an editable overlay in its rotated page frame."""

    def __init__(
        self,
        page: QGraphicsItem,
        geometry: PageGeometry,
        item: OverlayItem,
        font: QFont,
        image: QImage | None = None,
    ) -> None:
        """Create an overlay graphic and its four selection handles."""
        super().__init__(page)
        self.geometry = geometry
        self.font = font
        self.image = image
        self._scaled = QImage()
        self.box = QRectF()
        self.selected = False
        self.editing = False
        self.handles = [CornerHandle(self, page) for _ in range(4)]
        self.update_item(item)

    def update_item(self, item: OverlayItem) -> None:
        """Update the displayed geometry and reposition the handles."""
        self.prepareGeometryChange()
        self.item = item
        frame = item.frame(self.geometry)
        x0, y0, x1, y1 = frame.rect_to_display(item.rect)
        self.box = QRectF(0, 0, x1 - x0, y1 - y0)
        self.setPos(*self.geometry.to_display(*frame.to_canonical(x0, y0)))
        self.setRotation((self.geometry.rotation - item.turn) % 360)
        self.setZValue(20 if item.kind is Kind.WHITEOUT else 20.5)
        for handle, corner in zip(self.handles, corners(self.box), strict=False):
            handle.setPos(self.mapToParent(corner))
        self.set_selected(selected=self.selected)

    def set_selected(self, *, selected: bool) -> None:
        """Update selection state and handle visibility."""
        self.selected = selected
        for handle in self.handles:
            handle.setVisible(selected and not self.editing)
        self.update()

    def boundingRect(self) -> QRectF:  # noqa: N802  # PY-NAME-6: Qt override.
        """Return the overlay's bounds in local coordinates."""
        return self.box

    def dispose(self) -> None:
        """Remove the overlay and its handles from the scene."""
        scene = self.scene()
        for handle in self.handles:
            scene.removeItem(handle)
        self.handles.clear()
        scene.removeItem(self)

    def paint(
        self,
        painter: QPainter,
        _option: QStyleOptionGraphicsItem,
        _widget: QWidget | None = None,
    ) -> None:
        """Paint the item and its selection outline."""
        self.draw(painter)
        if self.selected and not self.editing:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#2878bd"), 0))
            painter.drawRect(self.box)

    def draw(self, painter: QPainter) -> None:
        """Paint the item's content without selection controls."""
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.item.kind is Kind.WHITEOUT:
            painter.fillRect(self.box, Qt.GlobalColor.white)
        elif (image := self.image) is not None:
            self._paint_image(painter, image)
        elif not self.editing:
            color = QColor.fromRgbF(*COLORS[self.item.color])
            if self.item.kind in TEXT_KINDS:
                self._paint_text(painter, color)
            else:
                self._paint_mark(painter, color)

    def _paint_image(self, painter: QPainter, image: QImage) -> None:
        device = painter.deviceTransform()
        size = device.mapRect(self.box).size().toSize()
        if self.rotation() % 180:
            size.transpose()
        if (
            0 < size.width() < image.width() / 2
            and 0 < size.height() < image.height() / 2
        ):
            if self._scaled.size() != size:
                self._scaled = image.scaled(
                    size,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            image = self._scaled
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(self.box, image)

    def _paint_text(self, painter: QPainter, color: QColor) -> None:
        size = self.item.size
        baseline = size * ASCENT
        for line in self.item.text.split("\n"):
            path = QPainterPath()
            path.addText(QPointF(), self.font, line)
            # Use the bundled font's advance in both output engines.
            painter.setFont(self.font)
            advance = painter.fontMetrics().horizontalAdvance(line)
            if advance:
                transform = (
                    QTransform()
                    .translate(0, baseline)
                    .scale(text_width(line, size) / advance, size / 100)
                )
                painter.fillPath(transform.map(path), color)
            baseline += line_height(size)

    def _paint_mark(self, painter: QPainter, color: QColor) -> None:
        side = self.box.width()
        painter.setPen(
            QPen(
                color,
                0.10 * side,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        for points in MARK_PATHS[self.item.kind]:
            path = QPainterPath(QPointF(points[0][0] * side, points[0][1] * side))
            for x, y in points[1:]:
                path.lineTo(x * side, y * side)
            painter.drawPath(path)
