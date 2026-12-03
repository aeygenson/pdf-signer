"""Select a page-local rectangle and copy a composited PNG."""

from typing import TYPE_CHECKING

import pymupdf
from PySide6.QtCore import (
    QBuffer,
    QByteArray,
    QIODevice,
    QMimeData,
    QPointF,
    QRectF,
    Qt,
)
from PySide6.QtGui import QImageWriter, QMouseEvent, QPalette, QPen
from PySide6.QtWidgets import QApplication, QGraphicsRectItem

from pdf_signer.core.geometry import Rect
from pdf_signer.i18n import tr

from .area_render import render_area
from .text_selection import page_at

if TYPE_CHECKING:
    from .main_window import MainWindow
    from .page_item import PageItem


class AreaTool:
    """Manage the rubber band and one-shot image clipboard copy."""

    def __init__(self, window: MainWindow) -> None:
        """Bind the tool to the window's page view."""
        self.window = window
        self.view = window.pages
        self.drag: tuple[PageItem, QPointF, QGraphicsRectItem] | None = None

    def press(self, event: QMouseEvent) -> None:
        """Start an area gesture on the page under the pointer."""
        scene = self.view.mapToScene(event.position().toPoint())
        if (page := page_at(self.view, scene)) is None:
            return
        self.cancel()
        start = page.mapFromScene(scene)
        item = QGraphicsRectItem(page)
        item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        item.setZValue(36)
        pen = QPen(
            self.view.palette().color(QPalette.ColorRole.Highlight),
            1,
            Qt.PenStyle.DashLine,
        )
        pen.setCosmetic(True)
        item.setPen(pen)
        self.drag = page, start, item

    def move(self, event: QMouseEvent) -> None:
        """Update the rectangle with the endpoint clamped to its page."""
        if self.drag is None:
            return
        page, start, item = self.drag
        point = page.mapFromScene(self.view.mapToScene(event.position().toPoint()))
        end = QPointF(
            min(page.rect.width(), max(0, point.x())),
            min(page.rect.height(), max(0, point.y())),
        )
        item.setRect(QRectF(start, end).normalized())

    def release(self, event: QMouseEvent) -> None:
        """Copy a valid area and disarm the tool after a successful copy."""
        if self.drag is None:
            return
        self.move(event)
        page, _, item = self.drag
        rect = item.rect()
        self.cancel()
        if min(rect.width(), rect.height()) < 4:
            self.view.link_message.emit(tr("area.too_small"))
        elif self.copy_area(
            page.index, (rect.left(), rect.top(), rect.right(), rect.bottom())
        ):
            self.window.editing.tools.clear_tool()

    def cancel(self) -> None:
        """Remove an in-progress rubber band."""
        if self.drag is not None:
            _, _, item = self.drag
            self.view.scene().removeItem(item)
            self.drag = None

    def copy_area(self, index: int, rect: Rect) -> bool:
        """Put PNG and native image data on the clipboard after rendering succeeds."""
        if not self.window.editing.finish_edits():
            return False
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            rendered = render_area(self.view, index, rect)
            image = rendered.image
            data = QByteArray()
            buffer = QBuffer(data)
            writer = QImageWriter(buffer, QByteArray(b"png"))
            if not buffer.open(QIODevice.OpenModeFlag.WriteOnly) or not writer.write(
                image
            ):
                self.view.link_message.emit(tr("area.failed"))
                return False
            mime = QMimeData()
            mime.setData("image/png", data)
            mime.setImageData(image)
            QApplication.clipboard().setMimeData(mime)
        except (
            pymupdf.mupdf.FzErrorBase,
            RuntimeError,
            ValueError,
            MemoryError,
            OverflowError,
        ):
            self.view.link_message.emit(tr("area.failed"))
            return False
        finally:
            QApplication.restoreOverrideCursor()
        self.view.link_message.emit(
            tr(
                "area.copied_capped" if rendered.capped else "area.copied",
                width=image.width(),
                height=image.height(),
                dpi=rendered.dpi,
            )
        )
        return True
