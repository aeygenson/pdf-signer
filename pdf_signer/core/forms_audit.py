"""Verify that flattened whiteouts discard covered form dictionaries."""

import pymupdf
from pymupdf import mupdf

from .forms_read import widget_rect
from .save import SaveError


def _value_objects(value: mupdf.PdfObj) -> set[int]:
    # A value can be an indirect string or an array of indirect choice strings.
    # Its references can survive separately from the field that owned it.
    pending = [value]
    xrefs: set[int] = set()
    while pending:
        item = pending.pop()
        if item.pdf_is_indirect():
            xref = int(item.pdf_to_num())
            if xref in xrefs:
                continue
            xrefs.add(xref)
        pending.extend(item.pdf_array_get(i) for i in range(item.pdf_array_len()))
    return xrefs


def covered_form_objects(
    document: pymupdf.Document, whiteouts: dict[int, list[pymupdf.Rect]]
) -> set[int]:
    """Collect covered widgets, their field ancestors, and indirect values."""
    pdf = mupdf.pdf_document_from_fz_document(document.this)
    fields: set[int] = set()
    values: set[int] = set()
    for index, rectangles in whiteouts.items():
        page = document[index]
        for xref, kind, _ in page.annot_xrefs():
            if kind != pymupdf.PDF_ANNOT_WIDGET:
                continue
            widget = pdf.pdf_load_object(xref)
            bounds = widget_rect(page, widget.pdf_dict_gets("Rect"))
            # If bounds are unusable, treat the widget as potentially covered.
            if bounds is None or any(
                rect.intersects(pymupdf.Rect(bounds)) for rect in rectangles
            ):
                values.update(_collect_field_objects(pdf, xref, fields))
    return fields | values


def _collect_field_objects(
    pdf: mupdf.PdfDocument, xref: int, fields: set[int]
) -> set[int]:
    values: set[int] = set()
    while xref > 0 and xref not in fields:
        fields.add(xref)
        field = pdf.pdf_load_object(xref)
        for key in ("V", "DV", "RV"):
            values.update(_value_objects(field.pdf_dict_gets(key)))
        xref = int(field.pdf_dict_gets("Parent").pdf_to_num())
    return values


def verify_form_objects(document: pymupdf.Document, covered: set[int]) -> None:
    """Reject a serialized candidate if garbage collection retained a field payload."""
    if any(document.xref_object(xref) not in ("", "null") for xref in covered):
        raise SaveError("save.retained_content")
