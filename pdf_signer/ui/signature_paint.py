"""Decode signature images and paint thumbnail previews."""

from PySide6.QtCore import (
    QModelIndex,
    QPersistentModelIndex,
    QPointF,
    QRectF,
    QSize,
    Qt,
)
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem

from pdf_signer.library.model import LibraryError, LibraryItem
from pdf_signer.library.store import Library

THUMB_ROLE = Qt.ItemDataRole.UserRole + 1


class ImageStore:
    """Cache decoded overlay images while their PNG bytes are current."""

    def __init__(self, images: dict[str, bytes]) -> None:
        """Associate the image cache with the overlay model's PNGs."""
        self.images = images
        self.decoded: dict[str, tuple[bytes, QImage]] = {}

    def get(self, image_id: str) -> QImage:
        """Return a decoded image, replacing a stale cached entry."""
        png = self.images[image_id]
        stored = self.decoded.get(image_id)
        if stored is None or stored[0] is not png:
            image = QImage.fromData(png, "PNG")  # type: ignore[arg-type]  # PY-TYPE-4: Qt accepts str for the format in this binding.
            stored = self.decoded[image_id] = png, image
        return stored[1]


def tile(png: bytes, size: QSize, dpr: float) -> QPixmap:
    """Draw an ink preview tile at the requested device pixel ratio."""
    pixmap = QPixmap(size * dpr)
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#ffffff"))
    painter.drawRoundedRect(QRectF(0, 0, size.width(), size.height()), 4, 4)
    if png:
        source = QImage.fromData(png, "PNG")  # type: ignore[arg-type]  # PY-TYPE-4: Qt accepts str for the format in this binding.
        image = source.scaled(
            (size - QSize(8, 8)) * dpr,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        image.setDevicePixelRatio(dpr)
        logical = image.deviceIndependentSize()
        painter.drawImage(
            QPointF(
                (size.width() - logical.width()) / 2,
                (size.height() - logical.height()) / 2,
            ),
            image,
        )
    painter.end()
    return pixmap


class ThumbCache:
    """Cache rendered signature thumbnail tiles."""

    def __init__(self, library: Library) -> None:
        """Clear cached thumbnails whenever the library changes."""
        self.library = library
        self._cache: dict[tuple[str, float], QPixmap] = {}
        library.changed.connect(self._cache.clear)

    def get(self, item: LibraryItem, dpr: float) -> QPixmap:
        """Return the thumbnail tile for the entry and display scale."""
        key = item.id, dpr
        if key not in self._cache:
            try:
                png = self.library.png_bytes(item.id)
            except LibraryError:
                png = b""
            self._cache[key] = tile(png, QSize(100, 40), dpr)
        return self._cache[key]


class ThumbnailDelegate(QStyledItemDelegate):
    """Show a thumbnail alongside the item text in a library list."""

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        """Draw the item text and its thumbnail."""
        thumb = index.data(THUMB_ROLE)
        if thumb is None:
            super().paint(painter, option, index)
            return
        width = round(thumb.deviceIndependentSize().width()) + 12
        shifted = QStyleOptionViewItem(option)
        shifted.rect.adjust(width, 0, 0, 0)
        super().paint(painter, shifted, index)
        painter.drawPixmap(option.rect.x() + 4, option.rect.y() + 4, thumb)

    def sizeHint(  # noqa: N802  # PY-NAME-6: Qt override.
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        """Return the space needed for the preview and item text."""
        size = super().sizeHint(option, index)
        thumb = index.data(THUMB_ROLE)
        return (
            size + (thumb.deviceIndependentSize().toSize() + QSize(12, 8))
            if thumb
            else size
        )
