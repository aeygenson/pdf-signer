"""Place PDF search match highlights in the page scene."""

from typing import TYPE_CHECKING, cast

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QGraphicsRectItem

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.search import SearchHit

if TYPE_CHECKING:
    from .page_view import PageView


def paint_search_hits(
    view: PageView, hits: list[SearchHit], *, layer: int
) -> list[tuple[int, QRectF]]:
    """Replace match rectangles and return their local display coordinates."""
    for item in view.highlights:
        view.scene().removeItem(item)
    view.highlights.clear()
    locations = []
    for hit in hits:
        page = view.pages[hit.page]
        for rect in hit.rects:
            document = cast(PdfDocument, view.document)
            x0, y0, x1, y1 = document.geometry(hit.page).rect_to_display(rect)
            local = QRectF(x0, y0, x1 - x0, y1 - y0)
            item = QGraphicsRectItem(local, page)
            item.setPen(QPen(Qt.PenStyle.NoPen))
            item.setBrush(QColor(255, 190, 0, 120))
            item.setZValue(layer)
            view.highlights.append(item)
            locations.append((hit.page, local))
    return locations
