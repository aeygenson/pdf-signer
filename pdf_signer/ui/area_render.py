"""Render a page region and its live overlay graphics at copy resolution."""

from dataclasses import dataclass
from math import ceil, floor
from typing import TYPE_CHECKING

import pymupdf
from PySide6.QtGui import QImage, QPainter

from pdf_signer.core import area
from pdf_signer.core.geometry import Rect

from .overlay_items import OverlayGraphic

if TYPE_CHECKING:
    from .page_item import PageItem
    from .page_view import PageView


@dataclass(frozen=True, slots=True)
class RenderedArea:
    """Store a composited image and the effective raster resolution."""

    image: QImage
    capped: bool
    dpi: int


def _grid(rect: Rect, scale: float) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = rect
    return floor(x0 * scale), floor(y0 * scale), ceil(x1 * scale), ceil(y1 * scale)


def _snap(rect: Rect, scale: float) -> tuple[Rect, float]:
    # MuPDF uses single-precision coordinates before rounding to its IRect.
    # Check those rounded dimensions before allocating the native pixmap.
    for _ in range(8):
        x0, y0, x1, y1 = _grid(rect, scale)
        snapped = (x0 / scale, y0 / scale, x1 / scale, y1 / scale)
        matrix = pymupdf.Matrix(scale, scale)
        pixel_rect = pymupdf.Rect(snapped) * matrix
        bounds = pixel_rect.irect
        if pixel_rect.is_infinite or max(map(abs, bounds)) >= 2**31 - 128:
            raise ValueError("Page area exceeds native raster coordinates")
        if bounds.is_empty:
            raise ValueError("Page area collapsed in native raster coordinates")
        if area.fits(bounds.width, bounds.height):
            return snapped, scale
        scale *= 0.99
    raise ValueError("Could not fit snapped page area")


def _paint_overlays(page: PageItem, image: QImage, clip: Rect) -> None:
    x0, y0, x1, y1 = clip
    with QPainter(image) as painter:
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        painter.scale(image.width() / (x1 - x0), image.height() / (y1 - y0))
        painter.translate(-x0, -y0)
        for graphic in page.childItems():
            if isinstance(graphic, OverlayGraphic) and graphic.isVisible():
                transform, valid = graphic.itemTransform(page)
                if valid:
                    painter.save()
                    painter.setWorldTransform(transform, combine=True)
                    graphic.draw(painter)
                    painter.restore()


def render_area(view: PageView, index: int, rect: Rect) -> RenderedArea:
    """Rasterize a display-space region in paper colours and composite overlays."""
    document = view.document
    if document is None:
        raise RuntimeError("No displayed document")
    x0, y0, x1, y1 = rect
    size = area.area_size(x1 - x0, y1 - y0)
    clip, scale = _snap(rect, size.scale)
    image = document.render(index, scale, dark=False, clip=clip)
    if image.isNull() or not area.fits(image.width(), image.height()):
        raise ValueError("Invalid rendered area")
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    if image.isNull():
        raise ValueError("Could not convert rendered area")
    _paint_overlays(view.pages[index], image, clip)
    return RenderedArea(image, size.capped or scale < size.scale, round(scale * 72))
