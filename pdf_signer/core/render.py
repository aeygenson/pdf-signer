"""Rasterize a PDF page for display in Qt."""

import pymupdf
from PySide6.QtGui import QImage

from .geometry import Rect


def render_page(
    page: pymupdf.Page,
    scale: float,
    dark: bool,  # noqa: FBT001  # PY-DEF-3: Preserve the positional public flag.
    clip: Rect | None = None,
) -> QImage:
    """Rasterize a page at pixels per point, optionally clipping in page space."""
    matrix = pymupdf.Matrix(scale, scale)  # type: ignore[no-untyped-call]  # PY-TYPE-4: PyMuPDF does not annotate Matrix construction.
    pixmap = page.get_pixmap(
        matrix=matrix,
        alpha=False,
        clip=pymupdf.Rect(clip) if clip is not None else None,  # type: ignore[no-untyped-call]  # PY-TYPE-4: PyMuPDF does not annotate Rect construction.
    )
    image = QImage(
        pixmap.samples,
        pixmap.width,
        pixmap.height,
        pixmap.stride,
        QImage.Format.Format_RGB888,
    ).copy()
    if dark:
        image.invertPixels()
    return image
