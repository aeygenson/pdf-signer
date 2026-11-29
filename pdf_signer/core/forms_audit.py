"""Verify that flattened whiteouts discard covered form payloads."""

import pymupdf
from pymupdf import mupdf

from .forms_read import widget_rect
from .save import SaveError


def _collect_objects(root: mupdf.PdfObj, xrefs: set[int]) -> None:
    pending = [root]
    while pending:
        item = pending.pop()
        if item.pdf_is_indirect():
            xref = int(item.pdf_to_num())
            if xref in xrefs:
                continue
            xrefs.add(xref)
        pending.extend(item.pdf_array_get(i) for i in range(item.pdf_array_len()))
        pending.extend(_dictionary_children(item))


def _dictionary_children(item: mupdf.PdfObj) -> list[mupdf.PdfObj]:
    children = []
    widget = item.pdf_dict_gets("Subtype").pdf_to_name() == "Widget"
    for index in range(item.pdf_dict_len()):
        key = item.pdf_dict_get_key(index).pdf_to_name()
        value = item.pdf_dict_get_val(index)
        # Skip the page backlink to keep the page tree out of the form graph.
        if (
            widget
            and key == "P"
            and value.pdf_dict_gets("Type").pdf_to_name() == "Page"
        ):
            continue
        children.append(value)
    return children


def covered_form_objects(
    document: pymupdf.Document, whiteouts: dict[int, list[pymupdf.Rect]]
) -> set[int]:
    """Collect covered widgets and the indirect objects in their form graphs."""
    pdf = mupdf.pdf_document_from_fz_document(document.this)
    covered: set[int] = set()
    for index, rectangles in whiteouts.items():
        page = document[index]
        for xref, kind, _ in page.annot_xrefs():
            if kind != pymupdf.PDF_ANNOT_WIDGET or xref in covered:
                continue
            widget = pdf.pdf_load_object(xref)
            bounds = widget_rect(page, widget.pdf_dict_gets("Rect"))
            # If bounds are unusable, treat the widget as potentially covered.
            if bounds is None or any(
                rect.intersects(pymupdf.Rect(bounds)) for rect in rectangles
            ):
                covered.add(xref)
                _collect_objects(widget, covered)
    return covered


def verify_form_objects(document: pymupdf.Document, covered: set[int]) -> None:
    """Reject a serialized candidate if garbage collection retained a field payload."""
    if any(document.xref_object(xref) not in ("", "null") for xref in covered):
        raise SaveError("save.retained_content")


def prune_resources(document: pymupdf.Document) -> None:
    """Drop unused resources that MuPDF's bake can leave shared across pages."""
    for index in range(document.page_count):
        document[index].clean_contents()
