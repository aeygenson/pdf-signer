"""Convert and constrain overlay rectangles in page coordinates."""

from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF

from pdf_signer.core.geometry import PageGeometry
from pdf_signer.core.overlay import TEXT_KINDS, Kind, OverlayItem, text_size

from .overlay_items import corners


def bounded(rect: QRectF, width: float, height: float) -> QRectF | None:
    """Constrain the rectangle to the page, or return None if it cannot fit."""
    if rect.width() > width + 1e-8 or rect.height() > height + 1e-8:
        return None
    return QRectF(
        min(max(0, rect.x()), max(0, width - rect.width())),
        min(max(0, rect.y()), max(0, height - rect.height())),
        rect.width(),
        rect.height(),
    )


def in_frame(item: OverlayItem, frame: PageGeometry, rect: QRectF) -> OverlayItem:
    """Store a frame-relative rectangle in canonical page coordinates."""
    return replace(
        item,
        rect=frame.rect_to_canonical(
            (rect.left(), rect.top(), rect.right(), rect.bottom())
        ),
    )


def frame_box(item: OverlayItem, frame: PageGeometry) -> QRectF:
    """Convert an overlay's canonical rectangle to its display frame."""
    x0, y0, x1, y1 = frame.rect_to_display(item.rect)
    return QRectF(x0, y0, x1 - x0, y1 - y0)


def reflow(item: OverlayItem, frame: PageGeometry) -> OverlayItem | None:
    """Resize text to match its content and keep it on the page."""
    pos = frame_box(item, frame).topLeft()
    w, h = text_size(item.text, item.size)
    if pos.x() + w > frame.display_size[0] or pos.y() + h > frame.display_size[1]:
        return None
    return in_frame(item, frame, QRectF(pos.x(), pos.y(), w, h))


def resize(
    item: OverlayItem, frame: PageGeometry, target: QPointF, corner: int
) -> OverlayItem:
    """Resize the overlay from the dragged corner within the page bounds."""
    rect = frame_box(item, frame)
    start = corners(rect)[corner]
    fixed = corners(rect)[(corner + 2) % 4]
    diagonal = start - fixed
    offset = target - fixed
    w, h = frame.display_size
    limit_x = fixed.x() if diagonal.x() < 0 else w - fixed.x()
    limit_y = fixed.y() if diagonal.y() < 0 else h - fixed.y()
    if item.kind is Kind.WHITEOUT:
        if min(limit_x, limit_y) < 4:
            return item
        x = min(limit_x, max(4, offset.x() * (-1 if diagonal.x() < 0 else 1)))
        y = min(limit_y, max(4, offset.y() * (-1 if diagonal.y() < 0 else 1)))
        target = fixed + QPointF(
            -x if diagonal.x() < 0 else x, -y if diagonal.y() < 0 else y
        )
    else:
        scale = QPointF.dotProduct(offset, diagonal) / QPointF.dotProduct(
            diagonal, diagonal
        )
        unit = item.size if item.kind in TEXT_KINDS else rect.width()
        low, high = (4, 200) if item.kind in TEXT_KINDS else (6, 400)
        if item.kind is Kind.SIGNATURE:
            low, high = 12, 600
        maximum = min(
            high / unit, limit_x / abs(diagonal.x()), limit_y / abs(diagonal.y())
        )
        if maximum < low / unit:
            return item
        scale = min(maximum, max(low / unit, scale))
        target = fixed + diagonal * scale
        if item.kind in TEXT_KINDS:
            item = replace(item, size=min(200, max(4, item.size * scale)))
    return in_frame(item, frame, QRectF(fixed, target).normalized())
