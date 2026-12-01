"""Audit covered content before and after baking a PDF."""

from dataclasses import dataclass, field

import pymupdf

from .forms_save import has_widgets
from .save import SaveError
from .whiteout import (
    WhiteoutFallback,
    appearance_forms,
    covered_annotations,
    covered_text,
)
from .whiteout_payloads import image_fingerprints, uses_optional_content, verify_images


@dataclass(slots=True)
class _Audit:
    redacted_images: set[int]
    fingerprints: set[bytes]
    terms: set[str] = field(default_factory=set)
    annotation_objects: set[int] = field(default_factory=set)
    affected_annotations: set[int] = field(default_factory=set)


def _audit_layers(
    out: pymupdf.Document,
    whiteouts_by_page: dict[int, list[pymupdf.Rect]],
    audit: _Audit,
) -> set[int]:
    layered_pages = {
        index for index in whiteouts_by_page if uses_optional_content(out[index])
    }
    if layered_pages:
        with pymupdf.open("pdf", out.tobytes()) as layer_copy:
            if layers := layer_copy.get_ocgs():
                layer_copy.set_layer(-1, basestate="ON", on=list(layers), off=[])
            layer_data = layer_copy.tobytes()
        with pymupdf.open("pdf", layer_data) as layer_pdf:
            for index in layered_pages:
                page = layer_pdf[index]
                page.set_rotation(0)
                rects = whiteouts_by_page[index]
                audit.terms.update(covered_text(page, rects))
                audit.redacted_images.update(_covered_image_xrefs(page, rects))
        audit.fingerprints.update(image_fingerprints(out, audit.redacted_images))
    return layered_pages


def _prepare_whiteouts(
    out: pymupdf.Document,
    page: pymupdf.Page,
    whiteouts: list[pymupdf.Rect],
    index: int,
    audit: _Audit,
    *,
    raster_pages: frozenset[int],
) -> None:
    audit.terms.update(covered_text(page, whiteouts))
    annotations = covered_annotations(page, whiteouts)
    if annotations:
        audit.annotation_objects.update(
            annotations | appearance_forms(out, annotations)
        )
        if index not in raster_pages:
            audit.affected_annotations.add(index)
    covered_images = _covered_image_xrefs(page, whiteouts)
    audit.redacted_images.update(covered_images)
    audit.fingerprints.update(image_fingerprints(out, covered_images))
    if index not in raster_pages:
        _apply_whiteouts(page, whiteouts)
    else:
        _check_pending_redactions(page)


def _verify_saved(
    data: bytes,
    whiteouts_by_page: dict[int, list[pymupdf.Rect]],
    raster_pages: frozenset[int],
    audit: _Audit,
) -> set[int]:
    affected_images = set()
    if whiteouts_by_page:
        with pymupdf.open("pdf", data) as saved:
            affected_images = verify_images(
                saved, audit.redacted_images, audit.fingerprints
            )
            if raster_pages and any(
                saved.xref_object(xref) not in ("", "null")
                for xref in audit.annotation_objects
            ):
                raise SaveError("save.retained_content")
    return affected_images


def _raise_if_affected(
    out: pymupdf.Document,
    affected: set[int],
    affected_images: set[int],
    raster_pages: frozenset[int],
    *,
    flatten: bool,
) -> None:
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
