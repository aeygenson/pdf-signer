"""Read PDF link destinations and their clickable regions."""

from dataclasses import dataclass
from math import isfinite

import pymupdf

from .geometry import PageGeometry, Rect


@dataclass(frozen=True)
class PageLink:
    """Describe a link hotspot and its optional destination."""

    rect: Rect
    address: str | None = None
    destination: int | None = None


def read_links(
    page: pymupdf.Page, geometry: PageGeometry, page_count: int
) -> list[PageLink]:
    """Return canonical link hotspots for a page."""
    links = []
    for entry in page.get_links():
        # MuPDF reports link hotspots in rotated display coordinates.
        rect = geometry.rect_to_canonical(tuple(entry["from"]))
        if entry["kind"] == pymupdf.LINK_URI:
            links.append(PageLink(rect, address=entry["uri"]))
        elif (
            entry["kind"] in (pymupdf.LINK_GOTO, pymupdf.LINK_NAMED)
            and 0 <= entry.get("page", -1) < page_count
        ):
            links.append(PageLink(rect, destination=entry["page"]))
        else:
            links.append(PageLink(rect))
    annotation_xrefs = page.annot_xrefs()  # type: ignore[no-untyped-call]  # PY-TYPE-4: PyMuPDF lacks a typed annot_xrefs method.
    annotations = [
        xref for xref, kind, _ in annotation_xrefs if kind == pymupdf.PDF_ANNOT_LINK
    ]
    if len(annotations) > len(links):
        links.extend(_blocked_hotspots(page, annotations))
    return links


def _blocked_hotspots(page: pymupdf.Page, annotations: list[int]) -> list[PageLink]:
    # MuPDF omits some actions, including JavaScript. Retain only their hotspots
    # so a click can report a block. Resolved links take precedence in hit testing.
    left = page.cropbox.x0
    top = page.mediabox.y1 - page.cropbox.y0
    blocked = []
    for xref in annotations:
        kind, value = page.parent.xref_get_key(xref, "Rect")
        if kind != "array":
            continue
        try:
            x0, y0, x1, y1 = map(float, value[1:-1].split())
        except ValueError:
            continue
        if all(map(isfinite, (x0, y0, x1, y1))):
            rect = pymupdf.Rect(x0 - left, top - y1, x1 - left, top - y0).normalize()  # type: ignore[no-untyped-call]  # PY-TYPE-4: PyMuPDF leaves Rect and normalize untyped.
            blocked.append(PageLink(tuple(rect)))
    return blocked
