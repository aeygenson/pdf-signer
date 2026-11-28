"""Discover bundled handwriting fonts and check their character coverage."""

import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from unicodedata import category, normalize

import pymupdf

log = logging.getLogger(__name__)
CYRILLIC = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя"
_ROOT = Path(__file__).resolve().parents[1] / "resources" / "fonts" / "handwriting"
_FILES = (
    ("marckscript", "Marck Script", "MarckScript-Regular.ttf"),
    ("badscript", "Bad Script", "BadScript-Regular.ttf"),
    ("caveat", "Caveat", "Caveat[wght].ttf"),
    ("greatvibes", "Great Vibes", "GreatVibes-Regular.ttf"),
    ("dancingscript", "Dancing Script", "DancingScript[wght].ttf"),
    ("allura", "Allura", "Allura-Regular.ttf"),
    ("alexbrush", "Alex Brush", "AlexBrush-Regular.ttf"),
    ("sacramento", "Sacramento", "Sacramento-Regular.ttf"),
)


@dataclass(frozen=True)
class HandFont:
    """Describe a bundled handwriting font."""

    key: str
    family: str
    path: Path
    cyrillic: bool


@cache
def open_font(path: Path) -> pymupdf.Font:
    """Open the bundled handwriting font at the given path."""
    return pymupdf.Font(fontfile=str(path))


def _load_fonts() -> tuple[HandFont, ...]:
    fonts = []
    for key, family, filename in _FILES:
        path = _ROOT / family / filename
        try:
            if not path.is_file():
                raise FileNotFoundError
            font = open_font(path)
        except OSError, RuntimeError, ValueError, pymupdf.mupdf.FzErrorBase:
            log.warning("Unable to load handwriting font %s", key)
            continue
        cyrillic = all(font.has_glyph(ord(char), fallback=False) for char in CYRILLIC)
        fonts.append(HandFont(key, family, path, cyrillic))
    return tuple(fonts)


FONTS = _load_fonts()


def needed_chars(text: str) -> set[str]:
    """Return the distinct characters that need glyphs."""
    return {char for char in normalize("NFC", text) if not char.isspace()}


def clean_typed(text: str) -> str:
    """Normalize typed signature text."""
    text = normalize("NFC", text).replace("\r\n", "\n")
    clean = "".join(
        " " if char.isspace() else char
        for char in text
        if char in "\r\n\t" or not category(char).startswith("C")
    )
    return clean.strip()[:40].rstrip()


def covers(font: HandFont, text: str) -> bool:
    """Check whether the font covers the supplied text."""
    face = open_font(font.path)
    return all(face.has_glyph(ord(char), fallback=False) for char in needed_chars(text))


def fonts_for(text: str) -> list[HandFont]:
    """Return handwriting fonts that cover the supplied text."""
    return [font for font in FONTS if covers(font, text)]
