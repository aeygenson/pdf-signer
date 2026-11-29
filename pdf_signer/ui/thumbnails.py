"""Show a scrollable panel of PDF page thumbnails."""

import logging
from collections import OrderedDict
from typing import cast

from PySide6.QtCore import (
    QAbstractListModel,
    QEvent,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QPoint,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QPixmap, QWheelEvent
from PySide6.QtWidgets import QListView, QVBoxLayout, QWidget

from pdf_signer.core.document import PdfDocument
from pdf_signer.i18n import tr, translator
from pdf_signer.settings import THUMBNAIL_MAX, THUMBNAIL_MIN

from .thumbnail_delegate import CurrentRole, PixmapRole, ThumbnailDelegate

log = logging.getLogger(__name__)
MARGIN = 24
_ROOT_INDEX = QModelIndex()


class ThumbnailModel(QAbstractListModel):
    """Render and cache previews for visible thumbnail rows."""

    size_requested = Signal(int)

    def __init__(self, view: QListView) -> None:
        """Connect thumbnail rendering to the list viewport."""
        super().__init__(view)
        self.view = view
        self.document: PdfDocument | None = None
        self.pixmaps: OrderedDict[int, QPixmap] = OrderedDict()
        self.current_row = -1
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.render_next)
        view.verticalScrollBar().valueChanged.connect(self.schedule)
        view.viewport().installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802  # PY-NAME-6: Qt override.
        """Respond to scrolling, resize, and display scale events."""
        if event.type() == QEvent.Type.Resize:
            width = self.view.viewport().width()
            if width >= MARGIN + THUMBNAIL_MIN:
                self.resize_icons(width)
        elif event.type() == QEvent.Type.Show:
            self.schedule()
        elif (
            event.type() == QEvent.Type.Wheel
            and cast(QWheelEvent, event).modifiers()
            & Qt.KeyboardModifier.ControlModifier
        ):
            wheel = cast(QWheelEvent, event)
            delta = wheel.angleDelta().y() or wheel.pixelDelta().y()
            if delta:
                self.size_requested.emit(20 if delta > 0 else -20)
            return True
        elif event.type() == QEvent.Type.DevicePixelRatioChange:
            self.pixmaps.clear()
            self.view.viewport().update()
            self.schedule()
        return super().eventFilter(watched, event)

    def resize_icons(self, width: int) -> None:
        """Resize the icons and refresh visible previews."""
        edge = min(THUMBNAIL_MAX, width - MARGIN)
        if edge != self.view.iconSize().width():
            self.view.setIconSize(QSize(edge, edge))
            self.pixmaps.clear()
        self.view.doItemsLayout()
        self.view.viewport().update()
        self.schedule()

    def set_document(self, document: PdfDocument | None) -> None:
        """Reset the list and preview cache for a different document."""
        self.beginResetModel()
        self.document = document
        self.pixmaps.clear()
        self.current_row = -1
        self.endResetModel()
        self.schedule()

    def rowCount(  # noqa: N802  # PY-NAME-6: Qt override.
        self, parent: QModelIndex | QPersistentModelIndex = _ROOT_INDEX
    ) -> int:
        """Return the number of pages at the model root."""
        return self.document.page_count if not parent.isValid() and self.document else 0

    def data(  # type: ignore[override]  # PY-TYPE-4: Preserve the existing required role argument on this Qt callback.
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int,
    ) -> str | QPixmap | bool | None:
        """Return the display, preview, or current-page data for a row."""
        if not index.isValid():
            return None
        row = index.row()
        if role == Qt.ItemDataRole.DisplayRole:
            return tr("page_number", page=row + 1)
        if role == PixmapRole:
            return self.pixmaps.get(row)
        if role == CurrentRole:
            return row == self.current_row
        return None

    def schedule(self) -> None:
        """Queue a render when the thumbnail list is visible."""
        if self.view.isVisible() and not self.timer.isActive():
            self.timer.start(0)

    def invalidate(self, index: int) -> None:
        """Drop one thumbnail while preserving the list selection."""
        self.pixmaps.pop(index, None)
        row = self.index(index)
        self.dataChanged.emit(row, row, [PixmapRole])
        self.schedule()

    def render_next(self) -> None:
        """Render one missing thumbnail in or near the viewport."""
        if not self.document or not self.view.isVisible():
            return
        view = self.view
        viewport = view.viewport()
        x = viewport.width() // 2
        first = view.indexAt(QPoint(x, 0))
        last = view.indexAt(QPoint(x, viewport.height() - 1))
        if not first.isValid():
            return
        start = max(0, first.row() - 1)
        stop = (
            min(self.rowCount(), last.row() + 3) if last.isValid() else self.rowCount()
        )
        for row in range(start, stop):
            if row in self.pixmaps:
                self.pixmaps.move_to_end(row)
                continue
            dpr = view.viewport().devicePixelRatioF()
            edge = view.iconSize().width() * dpr
            try:
                pixmap = QPixmap.fromImage(self.document.thumbnail(row, edge))
                pixmap.setDevicePixelRatio(dpr)
            except RuntimeError, ValueError:
                log.warning("Could not render PDF thumbnail %d", row + 1)
                pixmap = QPixmap()
            self.pixmaps[row] = pixmap
            # Limit the cache using a worst-case square raster at the current DPR.
            cache_limit = min(100, int((32 * 1024**2) / (4 * (edge + 1) ** 2)))
            if len(self.pixmaps) > max(cache_limit, stop - start):
                self.pixmaps.popitem(last=False)
            index = self.index(row)
            self.dataChanged.emit(index, index, [PixmapRole])
            self.schedule()
            break


class Thumbnails(QWidget):
    """Host the thumbnail list, model, and delegate."""

    page_selected = Signal(int)
    size_requested = Signal(int)

    def __init__(self) -> None:
        """Build the thumbnail panel and forward selection changes."""
        super().__init__()
        self.view = QListView()
        self.view.setViewMode(QListView.ViewMode.ListMode)
        self.view.setMovement(QListView.Movement.Static)
        self.view.setWrapping(False)
        self.view.setFlow(QListView.Flow.TopToBottom)
        self.view.setUniformItemSizes(True)
        self.view.setSpacing(0)
        self.view.setSelectionMode(QListView.SelectionMode.ExtendedSelection)
        self.view.setMouseTracking(False)
        self.view.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.model = ThumbnailModel(self.view)
        self.model.size_requested.connect(self.size_requested)
        self.view.setModel(self.model)
        self.view.setItemDelegate(ThumbnailDelegate(self.view))
        self.view.clicked.connect(lambda index: self.page_selected.emit(index.row()))
        self.view.activated.connect(lambda index: self.page_selected.emit(index.row()))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)
        self.setMinimumWidth(self.width_for_edge(THUMBNAIL_MIN))
        self.setMaximumWidth(self.width_for_edge(THUMBNAIL_MAX))
        self.model.resize_icons(200 + MARGIN)
        translator.changed.connect(self.retranslate)
        self.retranslate()

    def retranslate(self) -> None:
        """Translate the panel labels and refresh visible page numbers."""
        self.view.setAccessibleName(tr("thumbnails"))
        if self.model.rowCount():
            self.model.dataChanged.emit(
                self.model.index(0),
                self.model.index(self.model.rowCount() - 1),
                [Qt.ItemDataRole.DisplayRole],
            )

    def width_for_edge(self, edge: int) -> int:
        """Return the pane width needed for the supplied icon edge."""
        scrollbar = self.view.verticalScrollBar().sizeHint().width()
        return edge + MARGIN + scrollbar + 2 * self.view.frameWidth()

    def select_page(self, index: int) -> None:
        """Mark and scroll to the current document page."""
        item = self.model.index(index)
        previous = self.model.current_row
        self.model.current_row = index
        for row in {previous, index}:
            changed = self.model.index(row)
            if changed.isValid():
                self.model.dataChanged.emit(changed, changed, [CurrentRole])
        self.view.scrollTo(item)
