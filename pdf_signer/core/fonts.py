"""Measure overlay text with the same font used to bake it into PDFs."""

from pathlib import Path
from typing import cast

import pymupdf

FONT_NAME = "DejaVu Sans"


def overlay_font_path() -> Path:
    """Return the path to the bundled overlay font."""
    return (
        Path(__file__).resolve().parents[1] / "resources" / "fonts" / "DejaVuSans.ttf"
    )


_FONT = pymupdf.Font(fontfile=str(overlay_font_path()))  # type: ignore[no-untyped-call]  # PY-TYPE-4: PyMuPDF lacks a typed Font constructor.
ASCENT = cast("float", _FONT.ascender)
DESCENT = cast("float", _FONT.descender)


def text_width(text: str, size: float) -> float:
    """Return the text advance in points."""
    return cast("float", _FONT.text_length(text, fontsize=size))  # type: ignore[no-untyped-call]  # PY-TYPE-4: PyMuPDF lacks a typed text_length method.


def has_glyph(ch: str) -> bool:
    """Return whether the bundled font directly supports the character."""
    return bool(_FONT.has_glyph(ord(ch), fallback=False))  # type: ignore[no-untyped-call]  # PY-TYPE-4: PyMuPDF lacks a typed has_glyph method.
