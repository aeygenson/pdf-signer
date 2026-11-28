import pymupdf
from PySide6.QtGui import QImage

from .geometry import Rect


def render_page(page: pymupdf.Page, scale: float, dark: bool, clip: Rect | None = None) -> QImage:
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False,
                             clip=pymupdf.Rect(clip) if clip is not None else None)
    image = QImage(pixmap.samples, pixmap.width, pixmap.height,
                   pixmap.stride, QImage.Format.Format_RGB888).copy()
    if dark:
        image.invertPixels()
    return image
