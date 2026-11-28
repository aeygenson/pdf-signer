"""Represent overlay items and notify views when the model changes."""

import re
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from unicodedata import category, normalize

from PySide6.QtCore import QObject, Signal

from .fonts import ASCENT, DESCENT, has_glyph, text_width
from .geometry import PageGeometry, Point, Rect


class Kind(StrEnum):
    """Identify the content placed over a PDF page."""

    TEXT = "text"
    DATE = "date"
    CHECK = "check"
    CROSS = "cross"
    WHITEOUT = "whiteout"
    SIGNATURE = "signature"


TEXT_KINDS = (Kind.TEXT, Kind.DATE)
COLORS = {"black": (0, 0, 0), "blue": (0.04, 0.13, 0.45)}
DEFAULT_SIZE = 14.0
MARK_SIZE = 18.0
MARK_PATHS = {
    Kind.CHECK: (((0.15, 0.55), (0.40, 0.80), (0.85, 0.20)),),
    Kind.CROSS: (((0.18, 0.18), (0.82, 0.82)), ((0.82, 0.18), (0.18, 0.82))),
}


def sanitize_text(text: str) -> tuple[str, bool]:
    """Return normalized, supported text and whether filtering changed it."""
    text = normalize("NFC", text)
    supported = "".join(
        ch
        for ch in text
        if ch == "\n" or (not category(ch).startswith("C") and has_glyph(ch))
    )
    clean = "\n".join(supported.split("\n")[:20])[:500]
    return clean, clean != text


def line_height(size: float) -> float:
    """Return the overlay line height in points for the given font size."""
    return size * (ASCENT - DESCENT) * 1.15


def text_size(text: str, size: float) -> Point:
    """Return the width and height of the text block in points."""
    lines = text.split("\n")
    width = max(text_width(line, size) for line in lines)
    return width or size * 0.5, len(lines) * line_height(size)


@dataclass(frozen=True)
class OverlayItem:
    """Describe one immutable item in canonical page coordinates."""

    id: int
    kind: Kind
    page: int
    rect: Rect
    turn: int = 0
    text: str = ""
    size: float = DEFAULT_SIZE
    color: str = "black"
    image: str = ""

    def frame(self, page: PageGeometry) -> PageGeometry:
        """Return the page geometry at the item's orientation."""
        return PageGeometry(page.width, page.height, self.turn)


class OverlayModel(QObject):
    """Keep overlay items, signature bytes and Qt change signals."""

    item_added = Signal(object)
    item_removed = Signal(int)
    item_changed = Signal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        """Initialize an empty model."""
        super().__init__(parent)
        self._items: dict[int, OverlayItem] = {}
        self._last_id = 0
        self.images: dict[str, bytes] = {}

    def register_image(self, image_id: str, png: bytes) -> None:
        """Register signature bytes for use by overlays."""
        if not re.fullmatch(r"[0-9a-z_]{1,42}", image_id) or not png:
            raise ValueError("Invalid signature image")
        self.images.setdefault(image_id, png)

    def next_id(self) -> int:
        """Reserve and return the next item ID."""
        self._last_id += 1
        return self._last_id

    def add(self, item: OverlayItem) -> None:
        """Validate and add an item, then notify views."""
        if item.id in self._items:
            raise ValueError("Duplicate overlay id")
        self._validate(item)
        self._last_id = max(self._last_id, item.id)
        self._items[item.id] = item
        self.item_added.emit(item)

    def remove(self, item_id: int) -> OverlayItem:
        """Remove and return an item, then notify views."""
        item = self._items.pop(item_id)
        self.item_removed.emit(item_id)
        return item

    def get(self, item_id: int) -> OverlayItem:
        """Look up an item by ID."""
        return self._items[item_id]

    def items_on(self, source_page: int) -> list[OverlayItem]:
        """Return items on the source page in ID order."""
        return [item for item in self.items() if item.page == source_page]

    def items(self) -> list[OverlayItem]:
        """Return all items in ID order."""
        return [self._items[item_id] for item_id in sorted(self._items)]

    def replace(self, item: OverlayItem) -> None:
        """Validate and replace an item, emitting a signal when it changes."""
        old = self.get(item.id)
        self._validate(item)
        if item != old:
            self._items[item.id] = item
            self.item_changed.emit(item)

    def clear(self) -> None:
        """Remove all items and discard registered images."""
        for item_id in tuple(self._items):
            self.remove(item_id)
        self.images.clear()

    def _validate(self, item: OverlayItem) -> None:
        x0, y0, x1, y1 = item.rect
        if (
            item.id < 1
            or item.page < 0
            or not isinstance(item.kind, Kind)
            or item.turn not in (0, 90, 180, 270)
            or item.color not in COLORS
            or not 4 <= item.size <= 200
            or not all(map(isfinite, item.rect))
            or not (0 <= x0 < x1 and 0 <= y0 < y1)
            or sanitize_text(item.text) != (item.text, False)
            or (item.kind not in TEXT_KINDS and item.text)
            or (
                item.kind is Kind.SIGNATURE
                and (
                    not re.fullmatch(r"[0-9a-z_]{1,42}", item.image)
                    or item.image not in self.images
                )
            )
            or (item.kind is not Kind.SIGNATURE and item.image)
        ):
            raise ValueError("Invalid overlay item")
