"""Manage text gestures, page-local highlights and the text clipboard."""

from collections import OrderedDict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from PySide6.QtCore import QMimeData, QPoint, QPointF, QRectF
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from pdf_signer.core.geometry import Point, Rect
from pdf_signer.core.overlay import Kind
from pdf_signer.core.pagetext import PageText, TextStatus
from pdf_signer.i18n import tr

from .selection_layer import SelectionLayer

if TYPE_CHECKING:
    from .main_window import MainWindow
    from .page_item import PageItem
    from .page_view import PageView

CACHE_PAGES: Final = 8
SPAN_PAGES: Final = 10
_HINTS = {
    TextStatus.EMPTY: "select.no_text",
    TextStatus.TOO_MUCH: "select.too_much",
    TextStatus.FAILED: "select.failed",
}


@dataclass(frozen=True, order=True, slots=True)
class Caret:
    """Locate a text caret in display page order."""

    page: int
    pos: int


def page_at(
    view: PageView, scene: QPointF, *, nearest: bool = False
) -> PageItem | None:
    """Find the page at the pointer or the closest page in the viewport."""
    if view.document is None:
        return None
    pages = [view.pages[index] for index in view.nearby_pages()]
    for page in pages:
        if page.rect.contains(page.mapFromScene(scene)):
            return page
    if not nearest:
        return None

    def distance(page: PageItem) -> float:
        box = page.sceneBoundingRect()
        dx = max(box.left() - scene.x(), scene.x() - box.right(), 0)
        dy = max(box.top() - scene.y(), scene.y() - box.bottom(), 0)
        return dx * dx + dy * dy

    return min(pages, key=distance, default=None)


class TextSelection:
    """Track a caret range and resolve whiteouts against the live overlay model."""

    def __init__(self, window: MainWindow) -> None:
        """Bind text selection to the window's page view."""
        self.window = window
        self.view = window.pages
        self.anchor: Caret | None = None
        self.focus: Caret | None = None
        self.pressed_page: PageItem | None = None
        self.press_point: QPoint | None = None
        self.dragging = False
        self.span_limited = False
        self.cache: OrderedDict[int, PageText] = OrderedDict()
        self.layers: dict[int, SelectionLayer] = {}
        self.hinted: set[int] = set()

    def _text(self, index: int) -> PageText:
        if index in self.cache:
            self.cache.move_to_end(index)
        elif self.view.document is not None:
            self.cache[index] = self.view.document.page_text(index)
            if len(self.cache) > CACHE_PAGES:
                self.cache.popitem(last=False)
        return self.cache[index]

    def _canonical(self, page: PageItem, point: QPointF) -> Point:
        document = self.view.document
        if document is None:
            raise RuntimeError("No displayed document")
        return document.geometry(page.index).to_canonical(*point.toTuple())

    def over_text(self, page: PageItem, point: QPointF) -> bool:
        """Check whether a hover point is near positioned text."""
        return (
            self._text(page.index).caret_at(
                *self._canonical(page, point), 3 / self.view.zoom
            )
            is not None
        )

    def press(self, event: QMouseEvent) -> None:
        """Start a potential text drag or display a page text hint."""
        point = event.position().toPoint()
        scene = self.view.mapToScene(point)
        if (page := page_at(self.view, scene)) is None:
            return
        data = self._text(page.index)
        if data.status != TextStatus.OK:
            if page.index not in self.hinted:
                self.view.link_message.emit(tr(_HINTS[data.status]))
                self.hinted.add(page.index)
            return
        pos = data.caret_at(
            *self._canonical(page, page.mapFromScene(scene)), 3 / self.view.zoom
        )
        if pos is not None:
            self.anchor = self.focus = Caret(page.index, pos)
            self.pressed_page, self.press_point = page, point

    def move(self, event: QMouseEvent) -> bool:
        """Extend the selection once the pointer has crossed the drag threshold."""
        if self.anchor is None or self.press_point is None:
            return False
        point = event.position().toPoint()
        if (
            not self.dragging
            and (point - self.press_point).manhattanLength()
            < QApplication.startDragDistance()
        ):
            return False
        self.dragging = True
        if self.pressed_page is not None:
            self.pressed_page.pressed_link = None
        scene = self.view.mapToScene(point)
        if (page := page_at(self.view, scene, nearest=True)) is None:
            return True
        low, high = self.anchor.page - SPAN_PAGES + 1, self.anchor.page + SPAN_PAGES - 1
        index = min(high, max(low, page.index))
        data = self._text(index)
        if index != page.index:
            if not self.span_limited:
                self.view.link_message.emit(tr("select.span_limit", pages=SPAN_PAGES))
            pos = len(data.text) if page.index > index else 0
        else:
            nearest = data.caret_at(
                *self._canonical(page, page.mapFromScene(scene)), None
            )
            pos = 0 if nearest is None else nearest
        self.span_limited = index != page.index
        focus = Caret(index, pos)
        if focus != self.focus:
            self.set_range(self.anchor, focus)
        return True

    def release(self, event: QMouseEvent) -> bool:
        """Finish the drag and cancel link activation if it became a selection."""
        dragged = self.move(event)
        if (
            dragged
            and self.pressed_page is not None
            and self.view.scene().mouseGrabberItem() is self.pressed_page
        ):
            self.pressed_page.ungrabMouse()
        self.press_point = self.pressed_page = None
        self.dragging = False
        self.span_limited = False
        return dragged

    def double_click(self, event: QMouseEvent) -> bool:
        """Select the clicked word if there is one."""
        scene = self.view.mapToScene(event.position().toPoint())
        if (page := page_at(self.view, scene)) is None:
            return False
        bounds = self._text(page.index).word_at(
            *self._canonical(page, page.mapFromScene(scene)), 3 / self.view.zoom
        )
        if bounds is None:
            return False
        self.press_point = self.pressed_page = None
        page.pressed_link = None
        self.set_range(Caret(page.index, bounds[0]), Caret(page.index, bounds[1]))
        return True

    def _range(self) -> tuple[Caret, Caret] | None:
        if self.anchor is None or self.focus is None or self.anchor == self.focus:
            return None
        return min(self.anchor, self.focus), max(self.anchor, self.focus)

    def _bounds(
        self, index: int, data: PageText, first: Caret, last: Caret
    ) -> tuple[int, int]:
        start = first.pos if index == first.page else 0
        end = last.pos if index == last.page else len(data.text)
        return start, end

    def _covered(self, index: int) -> list[Rect]:
        document, overlay = self.view.document, self.view.overlay
        if document is None or overlay is None:
            return []
        return [
            item.rect
            for item in overlay.model.items_on(document.source_index(index))
            if item.kind == Kind.WHITEOUT
        ]

    def has_selection(self) -> bool:
        """Return whether the caret range is nonempty."""
        return self._range() is not None

    def selected_text(self) -> str:
        """Resolve the selected range against current page text and whiteouts."""
        if (bounds := self._range()) is None:
            return ""
        first, last = bounds
        parts = []
        for index in range(first.page, last.page + 1):
            data = self._text(index)
            parts.append(
                data.copy_text(
                    *self._bounds(index, data, first, last), self._covered(index)
                )
            )
        return "\n".join(parts) if any(parts) else ""

    def copy(self) -> bool:
        """Replace the clipboard with plain visible text if selection yields any."""
        if not (text := self.selected_text()):
            return False
        mime = QMimeData()
        mime.setText(text)
        QApplication.clipboard().setMimeData(mime)
        self.view.link_message.emit(tr("select.copied"))
        return True

    def set_range(self, anchor: Caret, focus: Caret) -> None:
        """Set the text range and repaint the visible highlights."""
        self.anchor, self.focus = anchor, focus
        self.refresh()

    def refresh(self) -> None:
        """Repaint nearby selected pages and synchronize the Copy action."""
        for layer in self.layers.values():
            self.view.scene().removeItem(layer)
            layer.deleteLater()
        self.layers.clear()
        self.window.actions["copy"].setEnabled(self.has_selection())
        document = self.view.document
        if document is None or (bounds := self._range()) is None:
            return
        first, last = bounds
        for index in self.view.nearby_pages():
            if not first.page <= index <= last.page:
                continue
            data = self._text(index)
            runs = data.runs(
                *self._bounds(index, data, first, last), self._covered(index)
            )
            geometry = document.geometry(index)
            rects = []
            for run in runs:
                x0, y0, x1, y1 = geometry.rect_to_display(run.bbox)
                rects.append(QRectF(x0, y0, x1 - x0, y1 - y0))
            if rects:
                self.layers[index] = SelectionLayer(self.view.pages[index], rects)

    def clear(self) -> None:
        """Clear the range and discard cached page text."""
        if self.pressed_page is not None:
            self.pressed_page.pressed_link = None
        self.press_point = self.pressed_page = None
        self.anchor = self.focus = None
        self.dragging = False
        self.span_limited = False
        self.cache.clear()
        self.refresh()

    def forget(self) -> None:
        """Drop references after the scene has destroyed the page items."""
        self.layers.clear()
        self.hinted.clear()
        self.pressed_page = None
        self.clear()

    def invalidate(self) -> None:
        """Discard cached extraction after a form value may have changed."""
        self.cache.clear()
        self.refresh()
