"""Bake overlays into a standalone PDF and audit retained content."""

import logging
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import cast

import pymupdf

from . import forms_audit
from .bake_audit import (
    _Audit,
    _audit_layers,
    _prepare_whiteouts,
    _raise_if_affected,
    _verify_saved,
)
from .bake_image import insert_signature
from .document import PdfDocument
from .fonts import ASCENT, overlay_font_path
from .forms_save import has_widgets, prepare_forms, select_form_pages
from .geometry import PageGeometry, Point
from .overlay import COLORS, MARK_PATHS, TEXT_KINDS, Kind, OverlayItem, line_height
from .save import SaveError
from .whiteout import rasterize, verify_stream_text
from .whiteout_payloads import image_fingerprints, strip_previews

log = logging.getLogger(__name__)


def bake(
    document: PdfDocument,
    items: Iterable[OverlayItem],
    *,
    raster_pages: frozenset[int] = frozenset(),
    images: Mapping[str, bytes] | None = None,
    flatten: bool = False,
) -> bytes:
    """Return the baked PDF bytes after verifying that redacted content is gone."""
    by_page: defaultdict[int, list[OverlayItem]] = defaultdict(list)
    for item in items:
        by_page[item.page].append(item)
    known: dict[str, int] = {}
    try:
        with pymupdf.open("pdf", document.export_bytes()) as out:
            prepared = _prepare_output(out, document, by_page, flatten=flatten)
            font_name = _font_name(out, by_page)
            text_added = prepared.text_added | _bake_pages(
                out,
                document,
                by_page,
                prepared.whiteouts,
                raster_pages,
                inputs=_PageBakeInputs(images, font_name, prepared.audit, known),
            )
            if text_added:
                out.subset_fonts(fallback=False)
            if prepared.covered_fields:
                forms_audit.prune_resources(out)
            data = forms_audit.serialize_form_output(
                out,
                prepared.deleted_objects,
                prepared.covered_fields,
                stable_xrefs=bool(prepared.whiteouts),
            )
            return _verified(out, data, prepared, raster_pages, flatten=flatten)
    except (RuntimeError, ValueError, OSError, pymupdf.mupdf.FzErrorBase) as error:
        log.warning("PDF bake failed (%s)", type(error).__name__)
        raise SaveError("save.failed") from error


@dataclass(frozen=True, slots=True)
class _PreparedOutput:
    deleted_objects: set[int]
    whiteouts: dict[int, list[pymupdf.Rect]]
    covered_fields: set[int]
    text_added: bool
    audit: _Audit
    layered_pages: set[int]


def _prepare_output(
    out: pymupdf.Document,
    document: PdfDocument,
    by_page: defaultdict[int, list[OverlayItem]],
    *,
    flatten: bool,
) -> _PreparedOutput:
    deleted_objects = select_form_pages(out, document.order)
    whiteouts = _whiteouts_by_page(document, by_page)
    covered_fields = (
        forms_audit.covered_form_objects(out, whiteouts) if flatten else set()
    )
    text_added = prepare_forms(out, flatten=flatten)
    redacted_images = strip_previews(out, set(whiteouts))
    audit = _Audit(redacted_images, image_fingerprints(out, redacted_images))
    layered_pages = _audit_layers(out, whiteouts, audit)
    return _PreparedOutput(
        deleted_objects, whiteouts, covered_fields, text_added, audit, layered_pages
    )


def _verified(
    out: pymupdf.Document,
    data: bytes,
    prepared: _PreparedOutput,
    raster_pages: frozenset[int],
    *,
    flatten: bool,
) -> bytes:
    audit = prepared.audit
    affected_images = _verify_saved(data, prepared.whiteouts, raster_pages, audit)
    data, affected_text = verify_stream_text(data, audit.terms, prepared.whiteouts)
    affected = (
        affected_text
        | affected_images
        | audit.affected_annotations
        | (prepared.layered_pages - raster_pages)
    )
    _raise_if_affected(out, affected, affected_images, raster_pages, flatten=flatten)
    return data


def _whiteouts_by_page(
    document: PdfDocument,
    by_page: defaultdict[int, list[OverlayItem]],
) -> dict[int, list[pymupdf.Rect]]:
    return {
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


def _font_name(
    out: pymupdf.Document, by_page: defaultdict[int, list[OverlayItem]]
) -> str:
    return (
        _unused_font_name(out)
        if any(item.kind in TEXT_KINDS for group in by_page.values() for item in group)
        else ""
    )


@dataclass(slots=True)
class _PageBakeInputs:
    images: Mapping[str, bytes] | None
    font_name: str
    audit: _Audit
    known: dict[str, int]


def _bake_pages(
    out: pymupdf.Document,
    document: PdfDocument,
    by_page: defaultdict[int, list[OverlayItem]],
    whiteouts_by_page: dict[int, list[pymupdf.Rect]],
    raster_pages: frozenset[int],
    *,
    inputs: _PageBakeInputs,
) -> bool:
    text_added = False
    for index, source in enumerate(document.order):
        if by_page[source]:
            page = out[index]
            geometry = document.geometry(index)
            # Redaction and image bounds must both use the unrotated frame.
            page.set_rotation(0)
            items_on_page = by_page[source]
            whiteouts = whiteouts_by_page.get(index, [])
            if whiteouts:
                _prepare_whiteouts(
                    out, page, whiteouts, index, inputs.audit, raster_pages=raster_pages
                )
            if index in raster_pages:
                if has_widgets(page):
                    raise SaveError("save.whiteout_form")
                page = rasterize(page, whiteouts)
            text_added |= _bake_page(
                page,
                geometry,
                items_on_page,
                inputs.font_name,
                inputs.images or {},
                inputs.known,
            )
            page.set_rotation(geometry.rotation)
        elif index in raster_pages:
            _rasterize_unedited(out[index])
    return text_added


def _rasterize_unedited(page: pymupdf.Page) -> None:
    if has_widgets(page):
        raise SaveError("save.whiteout_form")
    rotation = page.rotation
    page.set_rotation(0)
    rasterize(page, []).set_rotation(rotation)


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
