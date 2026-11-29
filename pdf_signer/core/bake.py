"""Bake overlays into a standalone PDF and audit retained content."""

import logging
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import cast

import pymupdf

from .bake_image import insert_signature
from .document import PdfDocument
from .fonts import ASCENT, overlay_font_path
from .forms_audit import covered_form_objects, prune_resources, verify_form_objects
from .forms_save import has_widgets, prepare_forms, select_form_pages
from .geometry import PageGeometry, Point
from .overlay import COLORS, MARK_PATHS, TEXT_KINDS, Kind, OverlayItem, line_height
from .save import SaveError
from .whiteout import (
    WhiteoutFallback,
    appearance_forms,
    covered_annotations,
    covered_text,
    rasterize,
    verify_stream_text,
)
from .whiteout_payloads import (
    image_fingerprints,
    strip_previews,
    uses_optional_content,
    verify_images,
)

log = logging.getLogger(__name__)


def bake(  # noqa: C901, PLR0915  # PY-DEF-2: Preserve the bake sequence pending a security-reviewed rewrite.
    document: PdfDocument,
    items: Iterable[OverlayItem],
    *,
    raster_pages: frozenset[int] = frozenset(),
    images: Mapping[str, bytes] | None = None,
    flatten: bool = False,
) -> bytes:
    """Return the baked PDF bytes after verifying that redacted content is gone."""
    by_page = defaultdict(list)
    for item in items:
        by_page[item.page].append(item)
    known: dict[str, int] = {}
    try:
        with pymupdf.open("pdf", document.export_bytes()) as out:
            select_form_pages(out, document.order)
            whiteouts_by_page = {
                index: rects
                for index, source in enumerate(document.order)
                if (
                    rects := [
                        pymupdf.Rect(item.rect)
                        for item in by_page[source]
                        if item.kind is Kind.WHITEOUT
                    ]
                )
            }
            covered_fields = (
                covered_form_objects(out, whiteouts_by_page) if flatten else set()
            )
            text_added = prepare_forms(out, flatten=flatten)
            redacted_images = strip_previews(out, set(whiteouts_by_page))
            fingerprints = image_fingerprints(out, redacted_images)
            terms = set()
            affected_annotations = set()
            annotation_objects = set()
            layered_pages = {
                index
                for index in whiteouts_by_page
                if uses_optional_content(out[index])
            }
            if layered_pages:
                with pymupdf.open("pdf", out.tobytes()) as layer_copy:
                    if layers := layer_copy.get_ocgs():
                        layer_copy.set_layer(
                            -1, basestate="ON", on=list(layers), off=[]
                        )
                    layer_data = layer_copy.tobytes()
                with pymupdf.open("pdf", layer_data) as audit:
                    for index in layered_pages:
                        page = audit[index]
                        page.set_rotation(0)
                        rects = whiteouts_by_page[index]
                        terms.update(covered_text(page, rects))
                        redacted_images.update(_covered_image_xrefs(page, rects))
                fingerprints.update(image_fingerprints(out, redacted_images))
            font_name = (
                _unused_font_name(out)
                if any(
                    item.kind in TEXT_KINDS
                    for group in by_page.values()
                    for item in group
                )
                else ""
            )
            for index, source in enumerate(document.order):
                if by_page[source]:
                    page = out[index]
                    geometry = document.geometry(index)
                    # Redaction and image bounds must both use the unrotated frame.
                    page.set_rotation(0)
                    items_on_page = by_page[source]
                    whiteouts = whiteouts_by_page.get(index, [])
                    if whiteouts:
                        terms.update(covered_text(page, whiteouts))
                        annotations = covered_annotations(page, whiteouts)
                        if annotations:
                            annotation_objects.update(
                                annotations | appearance_forms(out, annotations)
                            )
                            if index not in raster_pages:
                                affected_annotations.add(index)
                        covered_images = _covered_image_xrefs(page, whiteouts)
                        redacted_images.update(covered_images)
                        fingerprints.update(image_fingerprints(out, covered_images))
                        if index not in raster_pages:
                            _apply_whiteouts(page, whiteouts)
                        else:
                            _check_pending_redactions(page)
                    if index in raster_pages:
                        if has_widgets(page):
                            raise SaveError("save.whiteout_form")
                        page = rasterize(page, whiteouts)
                    text_added |= _bake_page(
                        page, geometry, items_on_page, font_name, images or {}, known
                    )
                    page.set_rotation(geometry.rotation)
                elif index in raster_pages:
                    page = out[index]
                    if has_widgets(page):
                        raise SaveError("save.whiteout_form")
                    rotation = page.rotation
                    page.set_rotation(0)
                    rasterize(page, []).set_rotation(rotation)
            if text_added:
                out.subset_fonts(fallback=False)
            if covered_fields:
                prune_resources(out)
            # Keep object IDs stable for the image audit. Prune unreachable
            # content before checking the actual serialized candidate.
            data = out.tobytes(
                garbage=1 if whiteouts_by_page else 3,
                deflate=True,
                encryption=pymupdf.PDF_ENCRYPT_NONE,
            )
            affected_images = set()
            if whiteouts_by_page:
                with pymupdf.open("pdf", data) as saved:
                    verify_form_objects(saved, covered_fields)
                    affected_images = verify_images(
                        saved, redacted_images, fingerprints
                    )
                    if raster_pages and any(
                        saved.xref_object(xref) not in ("", "null")
                        for xref in annotation_objects
                    ):
                        raise SaveError("save.retained_content")
            data, affected_text = verify_stream_text(data, terms, whiteouts_by_page)
            affected = (
                affected_text
                | affected_images
                | affected_annotations
                | (layered_pages - raster_pages)
            )
            if affected:
                if not flatten and any(has_widgets(out[index]) for index in affected):
                    raise SaveError("save.whiteout_form")
                key = (
                    "save.retained_image"
                    if affected == affected_images
                    else "save.retained_content"
                )
                if raster_pages:
                    raise SaveError(key)
                raise WhiteoutFallback(affected, key)
            return data
    except (RuntimeError, ValueError, OSError, pymupdf.mupdf.FzErrorBase) as error:
        log.warning("PDF bake failed (%s)", type(error).__name__)
        raise SaveError("save.failed") from error


def _unused_font_name(pdf: pymupdf.Document) -> str:
    used = {
        font[4]
        for page in cast(Iterable[pymupdf.Page], pdf)
        for font in page.get_fonts()
    }
    name = "ovl"
    while name in used:
        name += "x"
    return name


def _check_pending_redactions(page: pymupdf.Page) -> None:
    if any(kind == pymupdf.PDF_ANNOT_REDACT for _, kind, _ in page.annot_xrefs()):
        raise SaveError("save.pending_redactions")


def _apply_whiteouts(page: pymupdf.Page, whiteouts: list[pymupdf.Rect]) -> None:
    _check_pending_redactions(page)
    for rect in whiteouts:
        page.add_redact_annot(rect, fill=(1, 1, 1), cross_out=False)
    # Preserve line art outside the region, including paths that cross its edge.
    if not page.apply_redactions(
        images=pymupdf.PDF_REDACT_IMAGE_PIXELS,
        graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
        text=pymupdf.PDF_REDACT_TEXT_REMOVE,
    ):
        raise SaveError("save.failed")


def _covered_image_xrefs(page: pymupdf.Page, whiteouts: list[pymupdf.Rect]) -> set[int]:
    covered = {
        image["digest"]
        for image in page.get_image_info(hashes=True)
        if any(rect.intersects(pymupdf.Rect(image["bbox"])) for rect in whiteouts)
    }
    if not covered:
        return set()
    resources = {xref: mask for xref, mask, *_ in page.get_images()}
    digests = {xref: pymupdf.Pixmap(page.parent, xref).digest for xref in resources}
    # An unmatched occurrence can be inline or use a different pixel representation.
    # Keep all resource IDs as candidates if the occurrence could not be resolved.
    xrefs = (
        {xref for xref, digest in digests.items() if digest in covered}
        if covered <= set(digests.values())
        else set(resources)
    )
    return xrefs | {resources[xref] for xref in xrefs if resources[xref]}


def _bake_page(
    page: pymupdf.Page,
    geometry: PageGeometry,
    items: list[OverlayItem],
    font_name: str,
    images: Mapping[str, bytes],
    known: dict[str, int],
) -> bool:
    text_added = False
    for item in items:
        if item.kind is Kind.WHITEOUT:
            continue
        if item.kind is Kind.SIGNATURE:
            png = images.get(item.image)
            if not png:
                raise SaveError("save.failed")
            insert_signature(page, item, png, known)
            continue
        frame = item.frame(geometry)
        box = frame.rect_to_display(item.rect)
        if item.kind in TEXT_KINDS:
            text_added |= _insert_text(page, item, frame, box[:2], font_name)
        else:
            side = box[2] - box[0]
            for path in MARK_PATHS[item.kind]:
                points = [
                    frame.to_canonical(box[0] + x * side, box[1] + y * side)
                    for x, y in path
                ]
                page.draw_polyline(
                    points,
                    width=0.10 * side,
                    color=COLORS[item.color],
                    lineCap=1,
                    lineJoin=1,
                )
    return text_added


def _insert_text(
    page: pymupdf.Page,
    item: OverlayItem,
    frame: PageGeometry,
    origin: Point,
    font_name: str,
) -> bool:
    x, y = origin
    y += item.size * ASCENT
    for line in item.text.split("\n"):
        if line:
            inserted = page.insert_text(
                frame.to_canonical(x, y),
                line,
                fontsize=item.size,
                fontname=font_name,
                fontfile=str(overlay_font_path()),
                color=COLORS[item.color],
                rotate=item.turn,
            )
            if inserted != 1:
                raise SaveError("save.failed")
        y += line_height(item.size)
    return bool(item.text.strip("\n"))
