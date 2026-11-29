"""Lay out text inside a widget appearance in PDF points."""

from collections.abc import Iterator

from .forms_fonts import AppearanceFont

_PADDING = 2


def wrap(text: str, font: AppearanceFont, size: float, width: float) -> Iterator[str]:
    """Wrap paragraphs, splitting words too wide to fit on their own line."""
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split(" "):
            candidate = f"{line} {word}" if line else word
            if line and font.width(candidate, size) > width:
                yield line
                line = word
            else:
                line = candidate
            while len(line) > 1 and font.width(line, size) > width:
                end = 1
                while end < len(line) and font.width(line[: end + 1], size) <= width:
                    end += 1
                yield line[:end]
                line = line[end:]
        yield line


def text_run(font: AppearanceFont, text: str, x: float, y: float) -> str:
    """Position and encode one run in the appearance's local frame."""
    return f"1 0 0 1 {x:.5f} {y:.5f} Tm {font.encode(text)} Tj"


def aligned_x(
    font: AppearanceFont, text: str, size: float, width: float, align: int
) -> float:
    """Return the run origin for the field's quadding setting."""
    spare = width - font.width(text, size)
    if align == 1:
        return spare / 2
    if align == 2:
        return spare - _PADDING
    return _PADDING
