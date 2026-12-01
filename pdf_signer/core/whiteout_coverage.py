"""Collect content intersecting PDF whiteouts."""

from collections.abc import Iterable

import pymupdf

TEXT_FLAGS = pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES


def covered_text(page: pymupdf.Page, rects: list[pymupdf.Rect]) -> set[str]:
    """Collect words and runs of text that intersect the whiteout rectangles."""
    terms = set()

    def add_run(run: str) -> None:
        words = run.split()
        if words:
            terms.update(words)
            terms.add(" ".join(words))

    for block in page.get_text("rawdict", flags=TEXT_FLAGS)["blocks"]:
        for line in block["lines"]:
            run = []
            for span in line["spans"]:
                for char in span["chars"]:
                    if any(
                        rect.intersects(pymupdf.Rect(char["bbox"])) for rect in rects
                    ):
                        run.append(char["c"])
                    elif run:
                        add_run("".join(run))
                        run.clear()
            add_run("".join(run))
    for span in page.get_texttrace():
        chars = "".join(
            chr(code)
            if 0 <= code <= 0x10FFFF
            and any(rect.intersects(pymupdf.Rect(box)) for rect in rects)
            else " "
            for code, _, _, box in span["chars"]
        )
        add_run(chars)
    return terms


def covered_annotations(page: pymupdf.Page, rects: list[pymupdf.Rect]) -> set[int]:
    """Collect intersecting annotation and widget references and their popups."""
    annotations = (
        (annot.xref, annot.rect) for annot in (*page.annots(), *page.widgets())
    )
    covered = {
        xref
        for xref, bounds in annotations
        if any(rect.intersects(bounds) for rect in rects)
    }
    links = (page.parent.xref_get_key(xref, "Popup") for xref in covered)
    popups = {int(value.split()[0]) for kind, value in links if kind == "xref"}
    return covered | popups


def visible_text(page: pymupdf.Page, rects: Iterable[pymupdf.Rect]) -> str:
    """Extract text visible outside the whiteout rectangles."""
    # Structured extraction respects clipping. The trace additionally identifies
    # invisible text and text behind later opaque rectangles.
    opaque_rects = [
        (drawing["seqno"], drawing["items"][0][1])
        for drawing in page.get_drawings()
        if drawing.get("fill_opacity") == 1
        and len(drawing["items"]) == 1
        and drawing["items"][0][0] == "re"
    ]
    visible_chars = {
        (origin, code)
        for span in page.get_texttrace()
        if span["type"] != 3 and span["opacity"] > 0
        for code, _, origin, bounds in span["chars"]
        if not any(
            seq > span["seqno"] and box.contains(bounds) for seq, box in opaque_rects
        )
    }
    flags = TEXT_FLAGS | pymupdf.TEXT_IGNORE_ACTUALTEXT
    return "\n".join(
        "".join(
            char["c"]
            if (tuple(char["origin"]), ord(char["c"])) in visible_chars
            and not any(rect.intersects(pymupdf.Rect(char["bbox"])) for rect in rects)
            else " "
            for span in line["spans"]
            for char in span["chars"]
        )
        for block in page.get_text("rawdict", flags=flags)["blocks"]
        for line in block["lines"]
    )
