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


def deleted_form_objects(
    document: pymupdf.Document, order: tuple[int, ...]
) -> tuple[set[int], set[int]]:
    """Return deleted page xrefs and fields exclusively associated with them."""
    deleted = set(range(document.page_count)).difference(order)
    if not deleted:
        return set(), set()
    pdf = mupdf.pdf_document_from_fz_document(document.this)
    removed_fields = _page_field_objects(document, pdf, deleted)
    retained_fields = _page_field_objects(document, pdf, set(order))
    return (
        {document.page_xref(index) for index in deleted},
        removed_fields - retained_fields,
    )


def _page_field_objects(
    document: pymupdf.Document, pdf: mupdf.PdfDocument, pages: set[int]
) -> set[int]:
    fields: set[int] = set()
    values: set[int] = set()
    for index in pages:
        for xref, kind, _ in document[index].annot_xrefs():
            if kind != pymupdf.PDF_ANNOT_WIDGET:
                continue
            field = pdf.pdf_load_object(xref)
            while xref and xref not in fields:
                fields.add(xref)
                for key in ("V", "DV", "RV"):
                    _collect_objects(field.pdf_dict_gets(key), values)
                field = field.pdf_dict_gets("Parent")
                xref = int(field.pdf_to_num())
    return fields | values


def serialize_form_output(
    document: pymupdf.Document,
    deleted: set[int],
    covered: set[int],
    *,
    stable_xrefs: bool,
) -> bytes:
    """Garbage collect, then verify discarded objects against the saved bytes."""
    data: bytes = document.tobytes(
        garbage=1 if stable_xrefs or deleted or covered else 3,
        deflate=True,
        encryption=pymupdf.PDF_ENCRYPT_NONE,
    )
    if deleted or covered:
        with pymupdf.open("pdf", data) as saved:
            _verify_discarded(saved, deleted, "save.retained_deleted_page")
            _verify_discarded(saved, covered, "save.retained_content")
    return data


def _verify_discarded(document: pymupdf.Document, xrefs: set[int], key: str) -> None:
    if any(document.xref_object(xref) not in ("", "null") for xref in xrefs):
        raise SaveError(key)


def prune_resources(document: pymupdf.Document) -> None:
    """Drop unused resources that MuPDF's bake can leave shared across pages."""
    for index in range(document.page_count):
        document[index].clean_contents()
