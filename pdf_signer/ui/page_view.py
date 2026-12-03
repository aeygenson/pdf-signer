"""Lay out PDF pages and handle viewport navigation."""

from typing import TYPE_CHECKING, cast

from PySide6.QtCore import QEvent, QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QContextMenuEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPalette,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import QGraphicsRectItem, QGraphicsScene, QGraphicsView

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.search import SearchHit

from . import page_input, page_zoom
from .page_item import PageItem
from .page_visibility import nearby_pages, page_at_top
from .render_queue import RenderQueue
from .search_highlights import paint_search_hits

if TYPE_CHECKING:
    from .area_tool import AreaTool
    from .form_layer import FormInteraction
    from .overlay_interaction import OverlayInteraction
    from .text_selection import TextSelection

PAGE_LAYER = 0
FORM_LAYER = 10
OVERLAY_LAYER = 20
SEARCH_LAYER = 30
SELECTION_LAYER = 40


class PageView(QGraphicsView):
    """Manage the page scene, viewport zoom, and overlay input."""

    page_changed = Signal(int)
    zoom_changed = Signal(float)
    link_message = Signal(str)

    def __init__(self) -> None:
        """Create the graphics view and connect viewport changes to rendering."""
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.document: PdfDocument | None = None
        self.overlay: OverlayInteraction | None = None
        self.forms: FormInteraction | None = None
        self.selection: TextSelection | None = None
        self.area: AreaTool | None = None
        self.pages: list[PageItem] = []
        self.bottoms: list[float] = []
        self.highlights: list[QGraphicsRectItem] = []
        self.current_page = -1
        self.zoom = 1.0
        self.mode = "fit_width"
        self.dark = False
        self.renders = RenderQueue(self)
        self.zoom_delay = QTimer(self, interval=100, singleShot=True)
        self.zoom_delay.timeout.connect(self.renders.schedule)
        self.verticalScrollBar().valueChanged.connect(self.viewport_changed)
        self.horizontalScrollBar().valueChanged.connect(self.renders.schedule)
        self._background()

    def _background(self) -> None:
        self.setBackgroundBrush(self.palette().color(QPalette.ColorRole.Dark))

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Refresh the scene background when the palette changes."""
        super().changeEvent(event)
        if event.type() in (
            QEvent.Type.PaletteChange,
            QEvent.Type.ApplicationPaletteChange,
        ):
            self._background()
            if self.forms:
                self.forms.restyle()
            if self.selection:
                self.selection.refresh()

    def viewportEvent(self, event: QEvent) -> bool:  # noqa: N802  # PY-NAME-6: Qt override.
        """Refresh cached rendering when the display scale changes."""
        if event.type() == QEvent.Type.DevicePixelRatioChange and hasattr(
            self, "renders"
        ):
            self.renders.schedule()
        return super().viewportEvent(event)

    def set_document(self, document: PdfDocument, index: int = 0) -> None:
        """Rebuild the scene for the supplied document and page."""
        self.document = None
        self.renders.reset()
        if self.area:
            self.area.cancel()
        self.scene().clear()
        if self.selection:
            self.selection.forget()
        self.pages.clear()
        self.bottoms.clear()
        self.highlights.clear()
        sizes = [
            document.geometry(index).display_size
            for index in range(document.page_count)
        ]
        width = max(w for w, _ in sizes)
        top = 12.0
        for row, (w, h) in enumerate(sizes):
            item = PageItem(self, row, w, h)
            item.setPos(12 + (width - w) / 2, top)
            self.scene().addItem(item)
            self.pages.append(item)
            self.bottoms.append(top + h)
            top += h + 12
        self.scene().setSceneRect(0, 0, width + 24, top)
        self.document = document
        self.current_page = min(index, document.page_count - 1)
        if self.overlay:
            self.overlay.rebuild()
        if self.forms:
            self.forms.rebuild()
        self.fit(self.mode)
        self.go_to(min(index, document.page_count - 1))

    def reload_layout(self, index: int | None = None) -> None:
        """Rebuild the current document layout after a page operation."""
        self.set_document(
            cast(PdfDocument, self.document),
            self.current_page if index is None else index,
        )

    @property
    def editing_overlay(self) -> OverlayInteraction:
        """Return the overlay controller installed by the document editor."""
        return cast("OverlayInteraction", self.overlay)

    def event(self, event: QEvent) -> bool:
        """Offer shortcut override events to the text editor."""
        if event.type() == QEvent.Type.ShortcutOverride:
            overlay = getattr(self, "overlay", None)
            if overlay and overlay.shortcut_override(event):
                return True
        return super().event(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Dispatch the event or retain the graphics view's default handling."""
        if page_input.route_press(self, event):
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Dispatch the event or retain the graphics view's default handling."""
        if page_input.route_move(self, event):
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Dispatch the event or retain the graphics view's default handling."""
        if page_input.route_release(self, event):
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Dispatch the event or retain the graphics view's default handling."""
        if page_input.route_double_click(self, event):
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Dispatch the event or retain the graphics view's default handling."""
        if page_input.route_key(self, event):
            event.accept()
        else:
            super().keyPressEvent(event)

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Dispatch the event or retain the graphics view's default handling."""
        if page_input.route_context(self, event):
            event.accept()
        else:
            super().contextMenuEvent(event)

    def nearby_pages(self) -> list[int]:
        """Return the visible pages and adjacent render candidates."""
        return nearby_pages(self)

    def focusNextPrevChild(self, forward: bool) -> bool:  # noqa: N802, FBT001  # PY-NAME-6, PY-DEF-3: Qt focus traversal override.
        """Offer Tab or Shift+Tab to the active form."""
        if self.forms and self.forms.step(1 if forward else -1):
            return True
        return super().focusNextPrevChild(forward)

    def viewport_changed(self) -> None:
        """Update the current page and schedule rendering after scrolling."""
        if self.document:
            index = self.nearby_pages()[0]
            if self.current_page != index:
                self.current_page = index
                self.page_changed.emit(index)
            self.renders.schedule()
            if self.forms:
                self.forms.refresh()
            if self.selection:
                self.selection.refresh()

    def go_to(self, index: int, rect: QRectF | None = None) -> None:
        """Scroll to the page or center a page-local rectangle."""
        if self.document and 0 <= index < len(self.pages):
            item = self.pages[index]
            if rect is not None:
                self.centerOn(item.mapToScene(rect.center()))
            else:
                top = self.mapFromScene(item.scenePos()).y()
                bar = self.verticalScrollBar()
                bar.setValue(bar.value() + top - 8)
            self.viewport_changed()

    def page_at_top(self) -> int:
        """Return the page index at the viewport's top edge."""
        return page_at_top(self)

    def fit(self, mode: str, anchor: QPoint | None = None) -> None:
        """Adjust zoom to the requested fitting mode."""
        page_zoom.fit(self, mode, anchor)

    def zoom_by(self, factor: float, cursor: QPoint | None = None) -> None:
        """Scale the current zoom around a viewport point."""
        page_zoom.zoom_by(self, factor, cursor)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Keep the document fitted after a viewport resize."""
        if not self.document:
            super().resizeEvent(event)
            return
        anchor = self.mapToScene(QPoint())
        super().resizeEvent(event)
        self.fit(self.mode, QPoint())
        bar = self.verticalScrollBar()
        bar.setValue(bar.value() + self.mapFromScene(anchor).y())
        if self.mode == "custom":
            bar = self.horizontalScrollBar()
            bar.setValue(bar.value() + self.mapFromScene(anchor).x())
        self.viewport_changed()

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Zoom on Control-wheel and scroll normally otherwise."""
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom_by(
                1.2 ** (event.angleDelta().y() / 120), event.position().toPoint()
            )
            event.accept()
        else:
            super().wheelEvent(event)

    def set_dark(self, *, dark: bool) -> None:
        """Toggle dark page rendering and clear cached page pixels."""
        if dark != self.dark:
            self.dark = dark
            self.renders.reset()
            self.scene().update()
            self.renders.schedule()

    def show_hits(self, hits: list[SearchHit]) -> list[tuple[int, QRectF]]:
        """Draw search hits and return their page-local locations."""
        return paint_search_hits(self, hits, layer=SEARCH_LAYER)
