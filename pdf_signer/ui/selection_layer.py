"""Draw text selection highlights in display coordinates."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter, QPalette
from PySide6.QtWidgets import QGraphicsObject, QStyleOptionGraphicsItem, QWidget

if TYPE_CHECKING:
    from .page_item import PageItem


class SelectionLayer(QGraphicsObject):
    """A mouse-transparent highlight layer attached to a page."""

    def __init__(self, page: PageItem, rects: list[QRectF]) -> None:
        """Attach the highlight rectangles to their page."""
        super().__init__(page)
        self.page = page
        self.rects = rects
        self.setZValue(35)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)

    def boundingRect(self) -> QRectF:  # noqa: N802  # PY-NAME-6: Qt override.
        """Return the page bounds."""
        return self.page.rect

    def paint(
        self,
        painter: QPainter,
        _option: QStyleOptionGraphicsItem,
        _widget: QWidget | None = None,
    ) -> None:
        """Fill the selected runs with the current palette highlight."""
        color = self.page.view.palette().color(QPalette.ColorRole.Highlight)
        color.setAlpha(90)
        for rect in self.rects:
            painter.fillRect(rect, color)
