"""Embed signature images in saved PDFs."""

import pymupdf

from .overlay import OverlayItem
from .save import SaveError


def insert_signature(
    page: pymupdf.Page, item: OverlayItem, png: bytes, known: dict[str, int]
) -> None:
    """Insert a signature, reusing its PDF object when already embedded."""
    source: dict[str, int | bytes]
    source = {"xref": known[item.image]} if item.image in known else {"stream": png}
    xref = page.insert_image(  # type: ignore[no-untyped-call]  # PY-TYPE-4: PyMuPDF lacks a typed insert_image method.
        pymupdf.Rect(item.rect),  # type: ignore[no-untyped-call]  # PY-TYPE-4: PyMuPDF lacks a typed Rect constructor.
        keep_proportion=False,
        overlay=True,
        rotate=item.turn,
        **source,
    )
    if not xref:
        raise SaveError("save.failed")
    known[item.image] = xref
