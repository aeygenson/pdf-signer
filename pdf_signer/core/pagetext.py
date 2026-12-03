"""Read and select bounded, positioned PDF text in stream order."""

from array import array
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum, auto
from math import hypot, isfinite
from typing import Final

import pymupdf
from pymupdf import mupdf

from .geometry import Rect

MAX_CHARS = 100_000
MAX_LINES = 20_000
_FLAGS: Final = pymupdf.TEXTFLAGS_RAWDICT & ~(
    pymupdf.TEXT_PRESERVE_IMAGES | pymupdf.TEXT_PRESERVE_LIGATURES
)


class TextStatus(StrEnum):
    """Outcome of page text extraction."""

    OK = auto()
    EMPTY = auto()
    TOO_MUCH = auto()
    FAILED = auto()


@dataclass(frozen=True, slots=True)
class TextLine:
    """Store a line's character range, bounds and writing direction."""

    start: int
    end: int
    bbox: Rect
    direction: tuple[float, float]


@dataclass(frozen=True, slots=True)
class TextRun:
    """Store a contiguous range of visible selected characters."""

    line: int
    start: int
    end: int
    bbox: Rect


def _union(first: Rect, second: Rect) -> Rect:
    return (
        min(first[0], second[0]),
        min(first[1], second[1]),
        max(first[2], second[2]),
        max(first[3], second[3]),
    )


def _overlaps(box: Rect, mask: Rect) -> bool:
    return (
        box[0] < mask[2] and mask[0] < box[2] and box[1] < mask[3] and mask[1] < box[3]
    )


def _glyph_box(box: Rect, previous: Rect | None) -> Rect:
    # MuPDF puts the trailing letters of a decomposed ligature at the edge
    # of its glyph with zero advance. They must share its whiteout coverage.
    left, top, right, bottom = box
    if previous is not None and (left == right or top == bottom):
        x0, y0, x1, y1 = previous
        if left <= x1 and right >= x0 and top <= y1 and bottom >= y0:
            return _union(previous, box)
    return box


def _distance(x: float, y: float, box: Rect) -> float:
    return hypot(max(box[0] - x, x - box[2], 0), max(box[1] - y, y - box[3], 0))


def _word(char: str) -> bool:
    return char.isalnum() or char == "_"


@dataclass(frozen=True, slots=True)
class PageText:
    """Store extracted text with packed character rectangles."""

    status: TextStatus
    text: str
    boxes: array[float]
    lines: tuple[TextLine, ...]

    def _box(self, index: int) -> Rect:
        offset = index * 4
        return (
            self.boxes[offset],
            self.boxes[offset + 1],
            self.boxes[offset + 2],
            self.boxes[offset + 3],
        )

    def _line_at(self, x: float, y: float, tolerance: float | None) -> TextLine | None:
        def score(line: TextLine) -> tuple[float, float]:
            x0, y0, x1, y1 = line.bbox
            return _distance(x, y, line.bbox), (x1 - x0) * (y1 - y0)

        if tolerance is None:
            return min(self.lines, key=score, default=None)
        return min(
            (
                line
                for line in self.lines
                if line.bbox[0] - tolerance <= x <= line.bbox[2] + tolerance
                and line.bbox[1] - tolerance <= y <= line.bbox[3] + tolerance
            ),
            key=score,
            default=None,
        )

    def caret_at(self, x: float, y: float, tolerance: float | None) -> int | None:
        """Return the caret nearest a canonical point."""
        line = self._line_at(x, y, tolerance)
        if line is None:
            return None
        dx, dy = line.direction
        target = dx * x + dy * y

        def center(index: int) -> float:
            x0, y0, x1, y1 = self._box(index)
            return (dx * (x0 + x1) + dy * (y0 + y1)) / 2

        def score(index: int) -> tuple[float, int]:
            delta = target - center(index)
            return abs(delta), -index if delta > 0 else index

        index = min(range(line.start, line.end), key=score)
        return index + int(target > center(index))

    def word_at(self, x: float, y: float, tolerance: float) -> tuple[int, int] | None:
        """Return the word or punctuation at a canonical point."""
        line = self._line_at(x, y, tolerance)
        if line is None:
            return None
        index = min(
            range(line.start, line.end), key=lambda i: _distance(x, y, self._box(i))
        )
        if _distance(x, y, self._box(index)) > tolerance or self.text[index].isspace():
            return None
        start, end = index, index + 1
        if _word(self.text[index]):
            while start > line.start and _word(self.text[start - 1]):
                start -= 1
            while end < line.end and _word(self.text[end]):
                end += 1
        return start, end

    def runs(self, start: int, end: int, covered: Sequence[Rect]) -> list[TextRun]:
        """Return visible runs in the selected character range."""
        runs = []
        for number, line in enumerate(self.lines):
            first, stop = max(start, line.start), min(end, line.end)
            if first >= stop:
                continue
            masks = [mask for mask in covered if _overlaps(line.bbox, mask)]
            if not masks and first == line.start and stop == line.end:
                runs.append(TextRun(number, first, stop, line.bbox))
                continue
            bounds = None
            for index in range(first, stop):
                box = self._box(index)
                if any(_overlaps(box, mask) for mask in masks):
                    if bounds is not None:
                        runs.append(TextRun(number, first, index, bounds))
                    first, bounds = index + 1, None
                else:
                    bounds = box if bounds is None else _union(bounds, box)
            if bounds is not None:
                runs.append(TextRun(number, first, stop, bounds))
        return runs

    def copy_text(self, start: int, end: int, covered: Sequence[Rect]) -> str:
        """Copy the visible characters with one separator between lines."""
        parts = []
        previous = None
        for run in self.runs(start, end, covered):
            if previous is not None and previous != run.line:
                parts.append("\n")
            parts.append(self.text[run.start : run.end])
            previous = run.line
        return "".join(parts)


def _empty(status: TextStatus) -> PageText:
    return PageText(status, "", array("f"), ())


def _allowed(char: str) -> bool:
    code = ord(char)
    return char == "\t" or (
        code >= 32 and not 0xD800 <= code <= 0xDFFF and code not in (0xFFFE, 0xFFFF)
    )


def _read(textpage: pymupdf.TextPage) -> PageText:
    if len(textpage.extractText()) > MAX_CHARS:
        return _empty(TextStatus.TOO_MUCH)
    boxes: array[float] = array("f")
    chars: list[str] = []
    lines: list[TextLine] = []
    raw_chars = raw_lines = 0
    for block in textpage.extractRAWDICT().get("blocks", ()):
        for line in block.get("lines", ()):
            raw_lines += 1
            if raw_lines > MAX_LINES:
                return _empty(TextStatus.TOO_MUCH)
            start = len(chars)
            bounds = None
            previous = None
            for span in line["spans"]:
                raw_chars += len(span["chars"])
                if raw_chars > MAX_CHARS:
                    return _empty(TextStatus.TOO_MUCH)
                for char in span["chars"]:
                    x0, y0, x1, y1 = char["bbox"]
                    box = (x0, y0, x1, y1)
                    value = char["c"]
                    if len(value) == 1 and _allowed(value) and all(map(isfinite, box)):
                        box = _glyph_box(box, previous)
                        previous = box
                        boxes.extend(box)
                        chars.append(value)
                        bounds = box if bounds is None else _union(bounds, box)
            if bounds is not None:
                dx, dy = line["dir"]
                direction = (
                    (dx, dy)
                    if isfinite(dx) and isfinite(dy) and (dx or dy)
                    else (1.0, 0.0)
                )
                lines.append(TextLine(start, len(chars), bounds, direction))
                boxes.extend((0, 0, 0, 0))
                chars.append("\n")
    if not lines:
        return _empty(TextStatus.EMPTY)
    del boxes[-4:]
    return PageText(TextStatus.OK, "".join(chars[:-1]), boxes, tuple(lines))


def _textpage(page: pymupdf.Page) -> pymupdf.TextPage:
    if page.first_widget is None:
        return page.get_textpage(flags=_FLAGS)
    # Page.get_textpage also executes widget appearances. Run the other two
    # page passes with the same flags and map their output to canonical space.
    matrix = mupdf.FzMatrix(*page.derotation_matrix)
    bounds = mupdf.fz_transform_rect(mupdf.fz_bound_page(page.this), matrix)
    text = mupdf.FzStextPage(bounds)
    device = mupdf.fz_new_stext_device(text, mupdf.FzStextOptions(_FLAGS))
    cookie = mupdf.FzCookie()
    mupdf.fz_run_page_contents(page.this, device, matrix, cookie)
    mupdf.fz_run_page_annots(page.this, device, matrix, cookie)
    mupdf.fz_close_device(device)
    return pymupdf.TextPage(text)


def read_page_text(page: pymupdf.Page) -> PageText:
    """Extract one page without propagating native text extraction failures."""
    try:
        return _read(_textpage(page))
    except (
        pymupdf.mupdf.FzErrorBase,
        RuntimeError,
        ValueError,
        MemoryError,
        OverflowError,
    ):
        return _empty(TextStatus.FAILED)
