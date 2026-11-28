"""Find text in PDF display order and locate matches in page coordinates."""

import re
from dataclasses import dataclass

import pymupdf

from .geometry import Rect


@dataclass(frozen=True)
class SearchHit:
    """Collect match rectangles in PDF points for one display page."""

    page: int
    rects: list[Rect]


def find_text(
    document: pymupdf.Document, text: str, order: tuple[int, ...] | None = None
) -> list[SearchHit]:
    """Return at most 1,000 matches across the pages in display order."""
    if not text.strip():
        return []
    hits = []
    remaining = 1000
    # MuPDF ignores ASCII case. Extract the original spelling of non-ASCII
    # matches and let MuPDF determine their rectangles using the same text page.
    pattern = (
        None
        if text.isascii()
        else re.compile(
            r"\s+".join(re.escape(word) for word in text.split()), re.IGNORECASE
        )
    )
    for index, source in enumerate(
        range(document.page_count) if order is None else order
    ):
        page = document[source]
        if pattern is None:
            rects = [tuple(rect) for rect in page.search_for(text)[:remaining]]
        else:
            text_page = page.get_textpage(flags=pymupdf.TEXTFLAGS_SEARCH)
            spellings = dict.fromkeys(pattern.findall(text_page.extractText()))
            locations: dict[Rect, None] = {}
            for spelling in spellings:
                for rect in page.search_for(spelling, textpage=text_page):
                    locations[tuple(rect)] = None
            rects = sorted(locations, key=lambda rect: (rect[1], rect[0]))[:remaining]
        if rects:
            hits.append(SearchHit(index, rects))
            remaining -= len(rects)
            if not remaining:
                break
    return hits
