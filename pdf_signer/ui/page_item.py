"""Paint PDF page rasters and route pointer input to page links."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QGraphicsObject,
    QGraphicsSceneHoverEvent,
    QGraphicsSceneMouseEvent,
    QStyleOptionGraphicsItem,
    QWidget,
)

from pdf_signer.core.links import PageLink
from pdf_signer.i18n import tr

from .overlay_items import CornerHandle, OverlayGraphic
from .page_input import text_mode
from .page_links import PageLinks

if TYPE_CHECKING:
    from .page_view import PageView


class PageItem(QGraphicsObject):
    """Represent one page and its link targets in the graphics scene."""

    def __init__(self, view: PageView, index: int, width: float, height: float) -> None:
        """Create the page surface at the supplied display size."""
        super().__init__()
        self.view = view
        self.index = index
        self.rect = QRectF(0, 0, width, height)
        self.links = PageLinks(view, index)
        self.pressed_link: PageLink | None = None
        self.setAcceptHoverEvents(True)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)

    def hoverMoveEvent(self, event: QGraphicsSceneHoverEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Show link feedback under the pointer."""
        link = self.links.at(event.pos())
        if self.view.overlay and self.view.overlay.tools.area:
            self.unsetCursor()
            self.setToolTip("")
        elif link is None:
            self.unsetCursor()
            if (
                self.view.selection
                and text_mode(self.view)
                and not any(
                    isinstance(item, (OverlayGraphic, CornerHandle))
                    for item in self.view.items(
                        self.view.mapFromScene(event.scenePos())
                    )
                )
                and self.view.selection.over_text(self, event.pos())
            ):
                self.setCursor(Qt.CursorShape.IBeamCursor)
            self.setToolTip("")
        else:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setToolTip(self.links.tooltip(link))

    def hoverLeaveEvent(self, _event: QGraphicsSceneHoverEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Clear link feedback when the pointer leaves the page."""
        self.unsetCursor()
        self.setToolTip("")

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Remember the pressed link for release to confirm."""
        self.pressed_link = self.links.at(event.pos())
        event.setAccepted(self.pressed_link is not None)

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Activate the link only if the press and release hit the same target."""
        link, self.pressed_link = self.pressed_link, None
        if (
            link is not None
            and self.rect.contains(event.pos())
            and self.links.at(event.pos()) is link
        ):
            self.links.activate(link)

    def boundingRect(self) -> QRectF:  # noqa: N802  # PY-NAME-6: Qt override.
        """Return the display bounds of the page."""
        return self.rect

    def paint(
        self,
        painter: QPainter,
        _option: QStyleOptionGraphicsItem,
        _widget: QWidget | None = None,
    ) -> None:
        """Paint the cached raster or a rendering error over the page background."""
        painter.fillRect(self.rect, QColor("#000000" if self.view.dark else "#ffffff"))
        preview = self.view.renders.preview(self.index)
        if preview is not None:
            pixmap, target = preview
            painter.save()
            painter.setClipRect(self.rect)
            painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
            painter.restore()
            return
        if self.index in self.view.renders.failed:
            painter.setPen(QColor("#ffffff" if self.view.dark else "#222222"))
            painter.drawText(
                self.rect, Qt.AlignmentFlag.AlignCenter, tr("error.render")
            )
