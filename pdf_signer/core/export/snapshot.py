"""Prepare the export snapshot on the GUI thread using the normal bake path."""

from collections.abc import Mapping, Sequence
from contextlib import suppress

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.overlay import MARK_PATHS, Kind, OverlayItem
from pdf_signer.core.whiteout import WhiteoutFallback

from .limits import MAX_PAGES, MAX_PDF_BYTES, Guard
from .model import ExportFormat, ExportJob, MarkSpec
from .preflight import check_overlay_images, preflight
from .verify import ExportError


def make_job(
    document: PdfDocument,
    items: Sequence[OverlayItem],
    images: Mapping[str, bytes],
    fmt: ExportFormat,
    sheet_prefix: str,
    *,
    guard: Guard,
) -> ExportJob:
    """Check resources, then bake a copy without rendering the vector marks."""
    if document.page_count > MAX_PAGES:
        raise ExportError("export.too_many_pages")
    if document.path is not None:
        # An already opened document remains usable if its directory entry is removed.
        with suppress(FileNotFoundError):
            if document.path.stat().st_size > MAX_PDF_BYTES:
                raise ExportError("export.too_large")
    preflight(document.pdf_for_export(), guard, source_order=document.order)
    selected = tuple(item for item in items if item.kind not in MARK_PATHS)
    used_images = {
        item.image: images[item.image]
        for item in selected
        if item.kind is Kind.SIGNATURE
        and document.display_index(item.page) is not None
        and item.image in images
    }
    check_overlay_images(used_images, guard)
    marks = []
    for item in items:
        index = document.display_index(item.page)
        if index is not None and item.kind in MARK_PATHS:
            geometry = document.geometry(index)
            box = geometry.rect_to_display(item.rect)
            rotation = (geometry.rotation - item.turn) % 360
            marks.append(MarkSpec(index, item.kind, item.color, box, rotation))
    try:
        data = bake(document, selected, images=used_images)
    except WhiteoutFallback as error:
        raise ExportError("export.whiteout_fallback") from error
    if len(data) > MAX_PDF_BYTES:
        raise ExportError("export.too_large")
    guard.check()
    return ExportJob(
        data,
        tuple(marks),
        any(item.kind is Kind.WHITEOUT for item in selected),
        fmt,
        sheet_prefix,
    )
