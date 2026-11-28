import logging
from collections import defaultdict
from collections.abc import Iterable

import pymupdf

from .document import PdfDocument
from .fonts import ASCENT, overlay_font_path
from .geometry import PageGeometry, Point
from .overlay import COLORS, MARK_PATHS, TEXT_KINDS, Kind, OverlayItem, line_height
from .save import SaveError

log = logging.getLogger(__name__)


def bake(document: PdfDocument, items: Iterable[OverlayItem]) -> bytes:
    by_page = defaultdict(list)
    for item in items:
        by_page[item.page].append(item)
    try:
        with pymupdf.open("pdf", document.export_bytes()) as out:
            out.select(list(document.order))
            text_added = False
            font_name = _unused_font_name(out) if any(item.kind in TEXT_KINDS
                                                      for group in by_page.values() for item in group) else ""
            for index, source in enumerate(document.order):
                if by_page[source]:
                    text_added |= _bake_page(out[index], document.geometry(index), by_page[source], font_name)
            if text_added:
                out.subset_fonts(fallback=False)
            return out.tobytes(garbage=3, deflate=True, encryption=pymupdf.PDF_ENCRYPT_NONE)
    except (RuntimeError, ValueError, OSError, pymupdf.mupdf.FzErrorBase) as error:
        log.warning("PDF bake failed (%s)", type(error).__name__)
        raise SaveError("save.failed") from error


def _unused_font_name(pdf: pymupdf.Document) -> str:
    used = {font[4] for page in pdf for font in page.get_fonts()}
    name = "ovl"
    while name in used:
        name += "x"
    return name


def _bake_page(page: pymupdf.Page, geometry: PageGeometry, items: list[OverlayItem], font_name: str) -> bool:
    # With /Rotate temporarily neutralized, insert space is crop-relative canonical space.
    page.set_rotation(0)
    whiteouts = [item for item in items if item.kind is Kind.WHITEOUT]
    if whiteouts:
        if any(kind == pymupdf.PDF_ANNOT_REDACT for _, kind, _ in page.annot_xrefs()):
            raise SaveError("save.pending_redactions")
        for item in whiteouts:
            page.add_redact_annot(pymupdf.Rect(item.rect), fill=(1, 1, 1), cross_out=False)
        # Preserve line art outside the region, including paths that cross its edge.
        page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_PIXELS,
                              graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
                              text=pymupdf.PDF_REDACT_TEXT_REMOVE)
    text_added = False
    for item in items:
        if item.kind is Kind.WHITEOUT:
            continue
        frame = item.frame(geometry)
        box = frame.rect_to_display(item.rect)
        if item.kind in TEXT_KINDS:
            text_added |= _insert_text(page, item, frame, box[:2], font_name)
        else:
            side = box[2] - box[0]
            for path in MARK_PATHS[item.kind]:
                points = [frame.to_canonical(box[0] + x * side, box[1] + y * side) for x, y in path]
                page.draw_polyline(points, width=0.10 * side, color=COLORS[item.color],
                                   lineCap=1, lineJoin=1)
    page.set_rotation(geometry.rotation)
    return text_added


def _insert_text(page: pymupdf.Page, item: OverlayItem, frame: PageGeometry,
                 origin: Point, font_name: str) -> bool:
    x, y = origin
    y += item.size * ASCENT
    for line in item.text.split("\n"):
        if line:
            inserted = page.insert_text(frame.to_canonical(x, y), line, fontsize=item.size,
                                        fontname=font_name, fontfile=str(overlay_font_path()),
                                        color=COLORS[item.color], rotate=item.turn)
            if inserted != 1:
                raise SaveError("save.failed")
        y += line_height(item.size)
    return bool(item.text.strip("\n"))
