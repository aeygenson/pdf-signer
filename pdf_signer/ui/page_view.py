from bisect import bisect_right

from PySide6.QtCore import QEvent, QPoint, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPalette, QPen, QResizeEvent, QTransform, QWheelEvent
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView

from ..core.document import PdfDocument
from ..core.search import SearchHit
from .page_item import PageItem
from .render_queue import RenderQueue

PAGE_LAYER = 0
FORM_LAYER = 10
OVERLAY_LAYER = 20
SEARCH_LAYER = 30
SELECTION_LAYER = 40


class PageView(QGraphicsView):
    page_changed = Signal(int)
    zoom_changed = Signal(float)
    link_message = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.document = None
        self.pages = []
        self.bottoms = []
        self.highlights = []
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
        color = self.palette().color(QPalette.ColorRole.Dark)
        self.setBackgroundBrush(color)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self._background()

    def viewportEvent(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.DevicePixelRatioChange and hasattr(self, "renders"):
            self.renders.schedule()
        return super().viewportEvent(event)

    def set_document(self, document: PdfDocument) -> None:
        self.document = None
        self.renders.reset()
        self.scene().clear()
        self.pages.clear()
        self.bottoms.clear()
        self.highlights.clear()
        sizes = [document.geometry(index).display_size for index in range(document.page_count)]
        width = max(w for w, _ in sizes)
        top = 12.0
        for index, (w, h) in enumerate(sizes):
            item = PageItem(self, index, w, h)
            item.setPos(12 + (width - w) / 2, top)
            self.scene().addItem(item)
            self.pages.append(item)
            self.bottoms.append(top + h)
            top += h + 12
        self.scene().setSceneRect(0, 0, width + 24, top)
        self.document = document
        self.current_page = 0
        self.fit(self.mode)
        self.verticalScrollBar().setValue(0)
        self.viewport_changed()

    def nearby_pages(self) -> list[int]:
        bounds = self.mapToScene(self.viewport().rect()).boundingRect()
        start = min(bisect_right(self.bottoms, bounds.top()), len(self.pages) - 1)
        end = min(bisect_right(self.bottoms, bounds.bottom()), len(self.pages) - 1)
        center = bounds.center().y()
        visible = range(start, end + 1)
        nearest = sorted(visible, key=lambda i: abs(self.pages[i].sceneBoundingRect().center().y() - center))
        return nearest + [i for i in (start - 1, end + 1) if 0 <= i < len(self.pages)]

    def viewport_changed(self) -> None:
        if self.document:
            index = self.nearby_pages()[0]
            if self.current_page != index:
                self.current_page = index
                self.page_changed.emit(index)
            self.renders.schedule()

    def go_to(self, index: int, rect: QRectF | None = None) -> None:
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
        return min(bisect_right(self.bottoms, self.mapToScene(QPoint()).y()), len(self.pages) - 1)

    def fit(self, mode: str, anchor: QPoint | None = None) -> None:
        self.mode = mode
        if not self.document or mode == "custom":
            return
        width = self.sceneRect().width()
        view_width = self.maximumViewportSize().width()
        factor = (view_width - 2) / width
        if mode == "fit_page":
            width, height = self.document.geometry(self.current_page).display_size
            factor = min((view_width - 2) / (width + 24),
                         (self.viewport().height() - 2) / (height + 24))
        self._set_zoom(factor, anchor if anchor is not None else self.viewport().rect().center())

    def zoom_by(self, factor: float, cursor: QPoint | None = None) -> None:
        if self.document:
            self.mode = "custom"
            self._set_zoom(self.zoom * factor,
                           cursor if cursor is not None else self.viewport().rect().center())

    def _set_zoom(self, factor: float, cursor: QPoint) -> None:
        old = self.mapToScene(cursor)
        zoom = min(8.0, max(0.1, factor))
        if 8.0 - zoom < 1e-9:
            zoom = 8.0
        if abs(zoom - self.zoom) < 1e-9:
            return
        self.zoom = zoom
        self.zoom_delay.start()
        self.renders.failed.clear()
        self.setTransform(QTransform.fromScale(zoom, zoom))
        delta = self.mapFromScene(old) - cursor
        for bar, amount in ((self.horizontalScrollBar(), delta.x()),
                            (self.verticalScrollBar(), delta.y())):
            bar.setValue(bar.value() + amount)
        self.zoom_changed.emit(self.zoom)
        self.viewport_changed()

    def resizeEvent(self, event: QResizeEvent) -> None:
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

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom_by(1.2 ** (event.angleDelta().y() / 120), event.position().toPoint())
            event.accept()
        else:
            super().wheelEvent(event)

    def set_dark(self, dark: bool) -> None:
        if dark != self.dark:
            self.dark = dark
            self.renders.reset()
            self.scene().update()
            self.renders.schedule()

    def show_hits(self, hits: list[SearchHit]) -> list[tuple[int, QRectF]]:
        for item in self.highlights:
            self.scene().removeItem(item)
        self.highlights.clear()
        locations = []
        for hit in hits:
            page = self.pages[hit.page]
            for rect in hit.rects:
                x0, y0, x1, y1 = self.document.geometry(hit.page).rect_to_display(rect)
                local = QRectF(x0, y0, x1 - x0, y1 - y0)
                item = self.scene().addRect(page.mapRectToScene(local), QPen(Qt.PenStyle.NoPen),
                                            QColor(255, 190, 0, 120))
                item.setZValue(SEARCH_LAYER)
                self.highlights.append(item)
                locations.append((hit.page, local))
        return locations
