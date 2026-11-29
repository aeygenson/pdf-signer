"""Find pages near the viewport in display coordinates."""

from bisect import bisect_right
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .page_view import PageView


def nearby_pages(view: PageView) -> list[int]:
    """Return visible page indices, nearest first, then adjacent pages."""
    bounds = view.mapToScene(view.viewport().rect()).boundingRect()
    start = min(bisect_right(view.bottoms, bounds.top()), len(view.pages) - 1)
    end = min(bisect_right(view.bottoms, bounds.bottom()), len(view.pages) - 1)
    center = bounds.center().y()
    nearest = sorted(
        range(start, end + 1),
        key=lambda index: abs(
            view.pages[index].sceneBoundingRect().center().y() - center
        ),
    )
    return nearest + [
        index for index in (start - 1, end + 1) if 0 <= index < len(view.pages)
    ]


def page_at_top(view: PageView) -> int:
    """Return the page at the viewport's top edge."""
    origin = view.viewport().rect().topLeft()
    return min(
        bisect_right(view.bottoms, view.mapToScene(origin).y()), len(view.pages) - 1
    )
