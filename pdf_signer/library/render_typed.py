"""Rasterize typed signatures using bundled handwriting fonts."""

from math import sqrt

import pymupdf

from pdf_signer.core.overlay import COLORS

from .hand_fonts import HandFont, clean_typed, covers, open_font
from .imaging import alpha_bbox, crop_alpha, make_png

_EM = 64
_MAX_PIXELS = 8_000_000


def _raster(
    page: pymupdf.Page, scale: float, clip: pymupdf.Rect | None = None
) -> tuple[bytes, int, int]:
    pixmap = page.get_pixmap(
        matrix=pymupdf.Matrix(scale, scale),
        alpha=True,
        colorspace=pymupdf.csGRAY,
        clip=clip,
    )
    return pixmap.samples[1::2], pixmap.width, pixmap.height


def render_typed(
    text: str, font: HandFont, color: str, *, width: int = 1200
) -> bytes | None:
    """Render an ink signature and return its PNG, if any."""
    text = clean_typed(text)
    if not text or not covers(font, text):
        return None
    face = open_font(font.path)
    margin = 0.6 * _EM
    with pymupdf.open() as pdf:
        page = pdf.new_page(
            width=face.text_length(text, fontsize=_EM) + 2 * margin,
            height=(face.ascender - face.descender) * _EM + 2 * margin,
        )
        writer = pymupdf.TextWriter(page.rect)
        writer.append(
            (margin, margin + face.ascender * _EM), text, font=face, fontsize=_EM
        )
        writer.write_text(page, color=(0, 0, 0))
        box = alpha_bbox(*_raster(page, 1))
        if box is None:
            return None
        goal = min(4000, max(16, width))
        minimum = 600 if goal >= 600 else 1
        padding = (-3, -3, 3, 3)
        clip = pymupdf.Rect(box) + padding
        maximum = min(
            sqrt(_MAX_PIXELS / ((clip.width + 2) * (clip.height + 2))),
            3990 / clip.height,
            3990 / clip.width,
        )
        scale = min(maximum, (goal - 8) / (box[2] - box[0]))
        result = crop_alpha(*_raster(page, scale, clip))
        if result and result[1] < minimum and scale < maximum:
            scale = min(maximum, scale * minimum / result[1] * 1.02)
            result = crop_alpha(*_raster(page, scale, clip))
    if result is None or not minimum <= result[1] <= 4000 or result[2] > 4000:
        return None
    red, green, blue = COLORS[color]
    rgb = round(red * 255), round(green * 255), round(blue * 255)
    return make_png(*result, rgb)
