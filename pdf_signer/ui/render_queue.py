"""Schedule and cache PDF page rasters for the viewport."""

import logging
import math
from collections import OrderedDict
from typing import TYPE_CHECKING, cast

from PySide6.QtCore import QObject, QRectF, QTimer
from PySide6.QtGui import QPixmap

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.geometry import Rect, scale_for

if TYPE_CHECKING:
    from .page_view import PageView

type RenderKey = tuple[float, float, bool, Rect | None]
type RenderBatch = tuple[
    float, float, bool, tuple[tuple[int, Rect | tuple[()] | None], ...]
]

log = logging.getLogger(__name__)


class RenderQueue(QObject):
    """Render visible page clips within a bounded pixmap cache."""

    budget = 256 * 1024**2

    def __init__(self, view: PageView) -> None:
        """Set up the cache and its single-shot render timer."""
        super().__init__(view)
        self.view = view
        self.cache: OrderedDict[int, tuple[RenderKey, QPixmap, int, QRectF]] = (
            OrderedDict()
        )
        self.bytes = 0
        self.failed: set[int] = set()
        self.batch: RenderBatch | None = None
        self.completed: set[int] = set()
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.render_next)

    def reset(self) -> None:
        """Discard cached rasters and cancel pending work."""
        self.timer.stop()
        self.cache.clear()
        self.failed.clear()
        self.batch = None
        self.completed.clear()
        self.bytes = 0

    def schedule(self) -> None:
        """Schedule the next page raster if the timer is idle."""
        if not self.timer.isActive():
            self.timer.start(0)

    def invalidate(self, index: int) -> None:
        """Drop one page raster and queue a replacement."""
        entry = self.cache.pop(index, None)
        if entry is not None:
            self.bytes -= entry[2]
        self.completed.discard(index)
        self.failed.discard(index)
        self.view.pages[index].update()
        self.schedule()

    def preview(self, index: int) -> tuple[QPixmap, QRectF] | None:
        """Return the cached pixmap and its target rectangle, if present."""
        entry = self.cache.get(index)
        if entry is not None:
            self.cache.move_to_end(index)
            return entry[1], entry[3]
        return None

    def render_next(self) -> None:
        """Render one missing raster from the current viewport batch."""
        view = self.view
        if not view.document or view.zoom_delay.isActive():
            return
        candidates = view.nearby_pages()
        dpr = view.viewport().devicePixelRatioF()
        scale = scale_for(view.zoom, dpr)
        requests = [
            (index, self.clip_for(index, scale, len(candidates)))
            for index in candidates
        ]
        batch = (scale, dpr, view.dark, tuple(requests))
        if batch != self.batch:
            self.batch = batch
            self.completed.clear()
        for index, clip in requests:
            if clip == ():
                continue
            key = scale, dpr, view.dark, cast(Rect | None, clip)
            entry = self.cache.get(index)
            if entry is not None and entry[0] == key:
                self.cache.move_to_end(index)
                continue
            if index not in self.failed and index not in self.completed:
                self.completed.add(index)
                self.render(index, key)
                self.schedule()
                break

    def clip_for(self, index: int, scale: float, count: int) -> Rect | tuple[()] | None:
        """Return a visible clip, None for a whole page, or an empty tuple for no clip."""
        view = self.view
        item = view.pages[index]
        width = math.ceil(item.rect.width() * scale)
        height = math.ceil(item.rect.height() * scale)
        if 4 * width * height <= self.budget // count and max(width, height) <= 16384:
            return None
        visible = view.mapToScene(view.viewport().rect()).boundingRect()
        view_rect = item.mapRectFromScene(visible)
        # Snap to a raster grid so small scroll changes can reuse the same clip.
        step = 128 / scale
        left = math.floor(view_rect.left() / step) * step
        top = math.floor(view_rect.top() / step) * step
        right = math.ceil(view_rect.right() / step) * step
        bottom = math.ceil(view_rect.bottom() / step) * step
        clip = item.rect.intersected(QRectF(left, top, right - left, bottom - top))
        if clip.isEmpty():
            return ()
        return clip.left(), clip.top(), clip.right(), clip.bottom()

    def render(self, index: int, key: RenderKey) -> None:
        """Render and cache a page request, recording any failures."""
        scale, dpr, dark, clip = key
        target = self.view.pages[index].rect
        if clip is not None:
            x0, y0, x1, y1 = clip
            target = QRectF(x0, y0, x1 - x0, y1 - y0)
        width, height = target.width(), target.height()
        # Keep even a single viewport raster within the cache budget.
        if (
            4 * (math.ceil(width * scale) + 1) * (math.ceil(height * scale) + 1)
            > self.budget
        ):
            scale = min(scale, math.sqrt(self.budget / (8 * width * height)))
        try:
            document = cast(PdfDocument, self.view.document)
            image = document.render(index, scale, dark=dark, clip=clip)
            pixmap = QPixmap.fromImage(image)
            if pixmap.isNull():
                raise ValueError("Empty page raster")  # noqa: TRY301  # PY-ERR-8: Use the same render failure bookkeeping as a rasterization error.
            pixmap.setDevicePixelRatio(dpr)
            size = 4 * pixmap.width() * pixmap.height()
            old = self.cache.pop(index, None)
            if old:
                self.bytes -= old[2]
            if size > self.budget:
                raise ValueError("Page raster exceeds cache budget")  # noqa: TRY301  # PY-ERR-8: Use the same render failure bookkeeping as a rasterization error.
            while self.cache and self.bytes + size > self.budget:
                _, entry = self.cache.popitem(last=False)
                self.bytes -= entry[2]
            self.cache[index] = key, pixmap, size, target
            self.bytes += size
        except RuntimeError, ValueError:
            log.warning("Could not render PDF page %d", index + 1)
            self.failed.add(index)
        self.view.pages[index].update()
