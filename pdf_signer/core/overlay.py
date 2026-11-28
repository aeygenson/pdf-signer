from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
import re
from unicodedata import category, normalize

from PySide6.QtCore import QObject, Signal

from .fonts import ASCENT, DESCENT, has_glyph, text_width
from .geometry import PageGeometry, Point, Rect


class Kind(StrEnum):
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
    Kind.CHECK: (((.15, .55), (.40, .80), (.85, .20)),),
    Kind.CROSS: (((.18, .18), (.82, .82)), ((.82, .18), (.18, .82))),
}


def sanitize_text(text: str) -> tuple[str, bool]:
    text = normalize("NFC", text)
    supported = "".join(ch for ch in text if ch == "\n" or (
        not category(ch).startswith("C") and has_glyph(ch)
    ))
    clean = "\n".join(supported.split("\n")[:20])[:500]
    return clean, clean != text


def line_height(size: float) -> float:
    return size * (ASCENT - DESCENT) * 1.15


def text_size(text: str, size: float) -> Point:
    lines = text.split("\n")
    width = max(text_width(line, size) for line in lines)
    return width or size * 0.5, len(lines) * line_height(size)


@dataclass(frozen=True)
class OverlayItem:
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
        return PageGeometry(page.width, page.height, self.turn)


class OverlayModel(QObject):
    item_added = Signal(object)
    item_removed = Signal(int)
    item_changed = Signal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._items: dict[int, OverlayItem] = {}
        self._last_id = 0
        self.images: dict[str, bytes] = {}

    def register_image(self, image_id: str, png: bytes) -> None:
        if not re.fullmatch(r"[0-9a-z_]{1,42}", image_id) or not png:
            raise ValueError("Invalid signature image")
        self.images.setdefault(image_id, png)

    def next_id(self) -> int:
        self._last_id += 1
        return self._last_id

    def add(self, item: OverlayItem) -> None:
        if item.id in self._items:
            raise ValueError("Duplicate overlay id")
        self._validate(item)
        self._last_id = max(self._last_id, item.id)
        self._items[item.id] = item
        self.item_added.emit(item)

    def remove(self, item_id: int) -> OverlayItem:
        item = self._items.pop(item_id)
        self.item_removed.emit(item_id)
        return item

    def get(self, item_id: int) -> OverlayItem:
        return self._items[item_id]

    def items_on(self, source_page: int) -> list[OverlayItem]:
        return [item for item in self.items() if item.page == source_page]

    def items(self) -> list[OverlayItem]:
        return [self._items[item_id] for item_id in sorted(self._items)]

    def replace(self, item: OverlayItem) -> None:
        old = self.get(item.id)
        self._validate(item)
        if item != old:
            self._items[item.id] = item
            self.item_changed.emit(item)

    def clear(self) -> None:
        for item_id in tuple(self._items):
            self.remove(item_id)
        self.images.clear()

    def _validate(self, item: OverlayItem) -> None:
        x0, y0, x1, y1 = item.rect
        if (item.id < 1 or item.page < 0 or not isinstance(item.kind, Kind)
                or item.turn not in (0, 90, 180, 270) or item.color not in COLORS
                or not 4 <= item.size <= 200 or not all(map(isfinite, item.rect))
                or not (0 <= x0 < x1 and 0 <= y0 < y1)
                or sanitize_text(item.text) != (item.text, False)
                or (item.kind not in TEXT_KINDS and item.text)
                or (item.kind is Kind.SIGNATURE and (
                    not re.fullmatch(r"[0-9a-z_]{1,42}", item.image) or item.image not in self.images))
                or (item.kind is not Kind.SIGNATURE and item.image)):
            raise ValueError("Invalid overlay item")
