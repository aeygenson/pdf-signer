from pathlib import Path

import pymupdf

FONT_NAME = "DejaVu Sans"


def overlay_font_path() -> Path:
    return Path(__file__).resolve().parents[1] / "resources" / "fonts" / "DejaVuSans.ttf"


_FONT = pymupdf.Font(fontfile=str(overlay_font_path()))
ASCENT = _FONT.ascender
DESCENT = _FONT.descender


def text_width(text: str, size: float) -> float:
    return _FONT.text_length(text, fontsize=size)


def has_glyph(ch: str) -> bool:
    return bool(_FONT.has_glyph(ord(ch), fallback=False))
