import logging
from collections import defaultdict
from collections.abc import Iterable

import pymupdf

from .document import PdfDocument
from .fonts import ASCENT, overlay_font_path
from .geometry import PageGeometry, Point
from .overlay import COLORS, MARK_PATHS, TEXT_KINDS, Kind, OverlayItem, line_height
from .save import SaveError
from .whiteout import (
    WhiteoutFallback, appearance_forms, covered_annotations, covered_text, rasterize, verify_stream_text,
)

log = logging.getLogger(__name__)


def bake(document: PdfDocument, items: Iterable[OverlayItem], *, raster_pages: frozenset[int] = frozenset()) -> bytes:
    by_page = defaultdict(list)
    for item in items:
        by_page[item.page].append(item)
    try:
        with pymupdf.open("pdf", document.export_bytes()) as out:
            out.select(list(document.order))
            text_added = False
            redacted_images = set()
            terms = set()
            whiteouts_by_page = {}
            affected_annotations = set()
            annotation_objects = set()
            font_name = _unused_font_name(out) if any(item.kind in TEXT_KINDS
                                                      for group in by_page.values() for item in group) else ""
            for index, source in enumerate(document.order):
                if by_page[source]:
                    page = out[index]
                    geometry = document.geometry(index)
                    # Redaction and image bounds must both use the unrotated frame.
                    page.set_rotation(0)
                    items_on_page = by_page[source]
                    whiteouts = [pymupdf.Rect(item.rect) for item in items_on_page if item.kind is Kind.WHITEOUT]
                    if whiteouts:
                        whiteouts_by_page[index] = whiteouts
                        terms.update(covered_text(page, whiteouts))
                        annotations = covered_annotations(page, whiteouts)
                        if annotations:
                            annotation_objects.update(annotations | appearance_forms(out, annotations))
                            if index not in raster_pages:
                                affected_annotations.add(index)
                        redacted_images.update(_apply_whiteouts(page, whiteouts))
                    if index in raster_pages:
                        page = rasterize(page, whiteouts)
                    text_added |= _bake_page(page, geometry, items_on_page, font_name)
                    page.set_rotation(geometry.rotation)
                elif index in raster_pages:
                    page = out[index]
                    rotation = page.rotation
                    page.set_rotation(0)
                    rasterize(page, []).set_rotation(rotation)
            if text_added:
                out.subset_fonts(fallback=False)
            # Keep object IDs stable for the image audit. Prune unreachable
            # content before checking the actual serialized candidate.
            data = out.tobytes(garbage=1 if whiteouts_by_page else 3, deflate=True,
                               encryption=pymupdf.PDF_ENCRYPT_NONE)
            affected_images = set()
            if redacted_images or annotation_objects:
                with pymupdf.open("pdf", data) as saved:
                    remaining = {xref for xref in redacted_images if saved.xref_is_stream(xref)}
                    referenced_images = set()
                    for page in saved:
                        referenced = {xref for image, mask, *_ in page.get_images() for xref in (image, mask)}
                        if remaining & referenced:
                            affected_images.add(page.number)
                            referenced_images.update(referenced)
                    if remaining - referenced_images:
                        raise SaveError("save.retained_image")
                    if raster_pages and any(saved.xref_object(xref) not in ("", "null")
                                            for xref in annotation_objects):
                        raise SaveError("save.retained_content")
            data, affected_text = verify_stream_text(data, terms, whiteouts_by_page)
            affected = affected_text | affected_images | affected_annotations
            if affected:
                key = "save.retained_image" if affected == affected_images else "save.retained_content"
                if raster_pages:
                    raise SaveError(key)
                raise WhiteoutFallback(affected, key)
            return data
    except (RuntimeError, ValueError, OSError, pymupdf.mupdf.FzErrorBase) as error:
        log.warning("PDF bake failed (%s)", type(error).__name__)
        raise SaveError("save.failed") from error


def _unused_font_name(pdf: pymupdf.Document) -> str:
    used = {font[4] for page in pdf for font in page.get_fonts()}
    name = "ovl"
    while name in used:
        name += "x"
    return name


def _apply_whiteouts(page: pymupdf.Page, whiteouts: list[pymupdf.Rect]) -> set[int]:
    if not whiteouts:
        return set()
    if any(kind == pymupdf.PDF_ANNOT_REDACT for _, kind, _ in page.annot_xrefs()):
        raise SaveError("save.pending_redactions")
    images = _covered_image_xrefs(page, whiteouts)
    for rect in whiteouts:
        page.add_redact_annot(rect, fill=(1, 1, 1), cross_out=False)
    # Preserve line art outside the region, including paths that cross its edge.
    if not page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_PIXELS,
                                 graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
                                 text=pymupdf.PDF_REDACT_TEXT_REMOVE):
        raise SaveError("save.failed")
    return images


def _covered_image_xrefs(page: pymupdf.Page, whiteouts: list[pymupdf.Rect]) -> set[int]:
    covered = {image["digest"] for image in page.get_image_info(hashes=True)
               if any(rect.intersects(pymupdf.Rect(image["bbox"])) for rect in whiteouts)}
    if not covered:
        return set()
    resources = {xref: mask for xref, mask, *_ in page.get_images()}
    digests = {xref: pymupdf.Pixmap(page.parent, xref).digest for xref in resources}
    # An unmatched occurrence can be inline or use a different pixel representation.
    # Keep all resource IDs as candidates if the occurrence could not be resolved.
    xrefs = {xref for xref, digest in digests.items()
             if digest in covered} if covered <= set(digests.values()) else set(resources)
    return xrefs | {resources[xref] for xref in xrefs if resources[xref]}


def _bake_page(page: pymupdf.Page, geometry: PageGeometry, items: list[OverlayItem], font_name: str) -> bool:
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
