from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem

from ..library.model import LibraryError, LibraryItem
from ..library.store import Library

THUMB_ROLE = Qt.ItemDataRole.UserRole + 1


class ImageStore:
    def __init__(self, images: dict[str, bytes]) -> None:
        self.images = images
        self.decoded: dict[str, tuple[bytes, QImage]] = {}

    def get(self, image_id: str) -> QImage:
        png = self.images[image_id]
        stored = self.decoded.get(image_id)
        if stored is None or stored[0] is not png:
            stored = self.decoded[image_id] = png, QImage.fromData(png, "PNG")
        return stored[1]


def tile(png: bytes, size: QSize, dpr: float) -> QPixmap:
    pixmap = QPixmap((size * dpr))
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#ffffff"))
    painter.drawRoundedRect(QRectF(0, 0, size.width(), size.height()), 4, 4)
    if png:
        image = QImage.fromData(png, "PNG").scaled((size - QSize(8, 8)) * dpr,
                                                    Qt.AspectRatioMode.KeepAspectRatio,
                                                    Qt.TransformationMode.SmoothTransformation)
        image.setDevicePixelRatio(dpr)
        logical = image.deviceIndependentSize()
        painter.drawImage(QPointF((size.width() - logical.width()) / 2,
                                  (size.height() - logical.height()) / 2), image)
    painter.end()
    return pixmap


class ThumbCache:
    def __init__(self, library: Library) -> None:
        self.library = library
        self._cache: dict[tuple[str, float], QPixmap] = {}
        library.changed.connect(self._cache.clear)

    def get(self, item: LibraryItem, dpr: float) -> QPixmap:
        key = item.id, dpr
        if key not in self._cache:
            try:
                png = self.library.png_bytes(item.id)
            except LibraryError:
                png = b""
            self._cache[key] = tile(png, QSize(100, 40), dpr)
        return self._cache[key]


class ThumbnailDelegate(QStyledItemDelegate):
    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        thumb = index.data(THUMB_ROLE)
        if thumb is None:
            super().paint(painter, option, index)
            return
        width = round(thumb.deviceIndependentSize().width()) + 12
        shifted = QStyleOptionViewItem(option)
        shifted.rect.adjust(width, 0, 0, 0)
        super().paint(painter, shifted, index)
        painter.drawPixmap(option.rect.x() + 4, option.rect.y() + 4, thumb)

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        size = super().sizeHint(option, index)
        thumb = index.data(THUMB_ROLE)
        return size + (thumb.deviceIndependentSize().toSize() + QSize(12, 8)) if thumb else size
