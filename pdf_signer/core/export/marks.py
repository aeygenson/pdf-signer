"""Rasterize export marks on the GUI thread."""

import pymupdf

from pdf_signer.core.overlay import COLORS, MARK_PATHS

from .model import ImageBlock, MarkSpec


def render_mark(mark: MarkSpec) -> ImageBlock:
    """Render the same stroke as bake on a small transparent canvas."""
    x0, y0, x1, y1 = mark.box
    side = 18
    with pymupdf.open() as document:
        page = document.new_page(width=side, height=side)
        for path in MARK_PATHS[mark.kind]:
            page.draw_polyline(
                [(x * side, y * side) for x, y in path],
                width=0.10 * side,
                color=COLORS[mark.color],
                lineCap=1,
                lineJoin=1,
            )
        page.set_rotation(mark.rotation)
        pixels = page.get_pixmap(matrix=pymupdf.Matrix(3, 3), alpha=True)
        return ImageBlock(pixels.tobytes("png"), "png", x1 - x0, y1 - y0)
