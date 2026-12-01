"""Bound table detection before PyMuPDF builds intersections and cells."""

from typing import Final, TypedDict, cast

import pymupdf

_MAX_DRAWINGS: Final = 20_000
# Bound pair comparisons even when many disjoint edges share coordinates.
_MAX_EDGE_PAIRS: Final = 250_000

type _Point = tuple[float, float]
type _Box = tuple[float, float, float, float]


class _Drawing(TypedDict):
    items: list[tuple[object, ...]]
    closePath: bool
    rect: _Box


def _edge_points(item: tuple[object, ...]) -> tuple[int, tuple[_Point, ...]]:
    match item:
        case ("l", start, end):
            return 1, (cast(_Point, start), cast(_Point, end))
        case ("re", rectangle, _):
            x0, y0, x1, y1 = cast(_Box, rectangle)
            points = [(x0, y0), (x1, y1)]
            # PyMuPDF uses the centre rule for thin rectangles.
            width, height = abs(x1 - x0), abs(y1 - y0)
            if width <= 3 and width < height:
                points.append((abs(x0 + x1) / 2, y0))
            if height <= 3 and height < width:
                points.append((x0, abs(y0 + y1) / 2))
            return 4, tuple(points)
        case ("qu", corners):
            return 4, cast(tuple[_Point, ...], corners)
        case _:
            return 0, ()


def within_drawing_budget(page: pymupdf.Page, max_candidates: int) -> bool:
    """Return whether the page fits the drawing and table-work budgets."""
    remaining = _MAX_DRAWINGS
    edges = 0
    xs: set[float] = set()
    ys: set[float] = set()
    width, height = page.rect.width, page.rect.height
    if page.rotation in (90, 270):
        width, height = height, width

    def add(point: _Point) -> None:
        x, y = point
        xs.add(min(width, max(0.0, x)))
        ys.add(min(height, max(0.0, y)))

    def check(drawing: _Drawing) -> None:
        nonlocal remaining, edges
        if remaining < 0:
            return
        items = drawing.get("items", [])
        remaining -= max(1, len(items))
        if remaining < 0:
            return
        # Merged path envelopes use extrema of the source bounding boxes.
        x0, y0, x1, y1 = drawing["rect"]
        add((x0, y0))
        add((x1, y1))
        # A standalone rectangle already supplies the edges of its envelope.
        match items:
            case [("re", _, _)]:
                pass
            case _:
                edges += 4 + int(drawing.get("closePath", False))
        for item in items:
            count, points = _edge_points(item)
            edges += count
            for point in points:
                add(point)

    # Stream paths so the drawing cap applies before retaining a page of paths.
    page.get_cdrawings(callback=check)
    if remaining < 0:
        return False
    # Edge pairs bound comparisons. Distinct axis coordinates bound grid points
    # even when shared cell borders contribute many copies of the same rule.
    pairs = (edges // 2) * ((edges + 1) // 2)
    return pairs <= _MAX_EDGE_PAIRS and min(pairs, len(xs) * len(ys)) <= max_candidates
