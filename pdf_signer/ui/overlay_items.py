from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter, QPainterPath, QPen, QTransform
from PySide6.QtWidgets import QGraphicsItem, QGraphicsRectItem, QStyleOptionGraphicsItem, QWidget

from ..core.fonts import ASCENT, overlay_font_path, text_width
from ..core.geometry import PageGeometry
from ..core.overlay import COLORS, MARK_PATHS, TEXT_KINDS, Kind, OverlayItem, line_height


def overlay_font() -> QFont:
    font_id = QFontDatabase.addApplicationFont(str(overlay_font_path()))
    font = QFont(QFontDatabase.applicationFontFamilies(font_id)[0])
    font.setPixelSize(100)
    font.setStyleStrategy(QFont.StyleStrategy.NoFontMerging)
    return font


def corners(rect: QRectF) -> tuple[QPointF, ...]:
    return rect.topLeft(), rect.topRight(), rect.bottomRight(), rect.bottomLeft()


class CornerHandle(QGraphicsRectItem):
    def __init__(self, owner: "OverlayGraphic", page: QGraphicsItem) -> None:
        super().__init__(-4, -4, 8, 8, page)
        self.owner = owner
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        self.setBrush(QColor("#ffffff"))
        self.setPen(QPen(QColor("#2878bd"), 0))
        self.setZValue(40)


class OverlayGraphic(QGraphicsItem):
    def __init__(self, page: QGraphicsItem, geometry: PageGeometry,
                 item: OverlayItem, font: QFont, image: QImage | None = None) -> None:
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
        self.prepareGeometryChange()
        self.item = item
        frame = item.frame(self.geometry)
        x0, y0, x1, y1 = frame.rect_to_display(item.rect)
        self.box = QRectF(0, 0, x1 - x0, y1 - y0)
        self.setPos(*self.geometry.to_display(*frame.to_canonical(x0, y0)))
        self.setRotation((self.geometry.rotation - item.turn) % 360)
        self.setZValue(20 if item.kind is Kind.WHITEOUT else 20.5)
        for handle, corner in zip(self.handles, corners(self.box)):
            handle.setPos(self.mapToParent(corner))
        self.set_selected(self.selected)

    def set_selected(self, selected: bool) -> None:
        self.selected = selected
        for handle in self.handles:
            handle.setVisible(selected and not self.editing)
        self.update()

    def boundingRect(self) -> QRectF:
        return self.box

    def dispose(self) -> None:
        scene = self.scene()
        for handle in self.handles:
            scene.removeItem(handle)
        self.handles.clear()
        scene.removeItem(self)

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem,
              widget: QWidget | None = None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.item.kind is Kind.WHITEOUT:
            painter.fillRect(self.box, Qt.GlobalColor.white)
        elif self.image is not None:
            self._paint_image(painter)
        elif not self.editing:
            color = QColor.fromRgbF(*COLORS[self.item.color])
            if self.item.kind in TEXT_KINDS:
                self._paint_text(painter, color)
            else:
                self._paint_mark(painter, color)
        if self.selected and not self.editing:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#2878bd"), 0))
            painter.drawRect(self.box)

    def _paint_image(self, painter: QPainter) -> None:
        device = painter.deviceTransform()
        size = device.mapRect(self.box).size().toSize()
        if self.rotation() % 180:
            size.transpose()
        image = self.image
        if 0 < size.width() < image.width() / 2 and 0 < size.height() < image.height() / 2:
            if self._scaled.size() != size:
                self._scaled = image.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation)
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
                transform = QTransform().translate(0, baseline).scale(text_width(line, size) / advance,
                                                                      size / 100)
                painter.fillPath(transform.map(path), color)
            baseline += line_height(size)

    def _paint_mark(self, painter: QPainter, color: QColor) -> None:
        side = self.box.width()
        painter.setPen(QPen(color, 0.10 * side, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        for points in MARK_PATHS[self.item.kind]:
            path = QPainterPath(QPointF(points[0][0] * side, points[0][1] * side))
            for x, y in points[1:]:
                path.lineTo(x * side, y * side)
            painter.drawPath(path)
