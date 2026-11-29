"""Prepare form dictionaries on the standalone save copy."""

import pymupdf
from pymupdf import mupdf

from .forms_audit import deleted_form_objects
from .save import SaveError


def select_form_pages(document: pymupdf.Document, order: tuple[int, ...]) -> set[int]:
    """Select pages, preserve form metadata and return xrefs to audit after save."""
    deleted_pages, deleted_fields = deleted_form_objects(document, order)
    catalog = document.pdf_catalog()
    keys = ("AcroForm", "Names/JavaScript", "OpenAction", "AA")
    saved = {key: document.xref_get_key(catalog, key) for key in keys}
    if deleted_pages and _opens_deleted_page(document, deleted_pages):
        del saved["OpenAction"]
    document.select(list(order))
    for key, (kind, value) in saved.items():
        if kind in ("array", "dict", "xref"):
            document.xref_set_key(document.pdf_catalog(), key, value)
    return deleted_pages | deleted_fields


def _opens_deleted_page(document: pymupdf.Document, deleted_pages: set[int]) -> bool:
    pdf = mupdf.pdf_document_from_fz_document(document.this)
    action = pdf.pdf_load_object(document.pdf_catalog()).pdf_dict_gets("OpenAction")
    destination = action
    if action.pdf_dict_gets("S").pdf_to_name() == "GoTo":
        # Preserve chains for the serialized audit. Dropping one could discard JS.
        if not action.pdf_dict_gets("Next").pdf_is_null():
            return False
        destination = action.pdf_dict_gets("D")
    return (
        bool(destination.pdf_array_len())
        and int(destination.pdf_array_get(0).pdf_to_num()) in deleted_pages
    )


def has_widgets(page: pymupdf.Page) -> bool:
    """Report whether rasterizing the page would discard form annotations."""
    return any(kind == pymupdf.PDF_ANNOT_WIDGET for _, kind, _ in page.annot_xrefs())


def _prune(fields: mupdf.PdfObj, widgets: set[int], active: set[int]) -> None:
    for index in reversed(range(fields.pdf_array_len())):
        field = fields.pdf_array_get(index)
        xref = int(field.pdf_to_num())
        kids = field.pdf_dict_gets("Kids")
        if xref in active:
            fields.pdf_array_delete(index)
            continue
        # Mark ancestors before recursing so malformed cycles cannot loop.
        active.add(xref)
        _prune(kids, widgets, active)
        if not kids.pdf_array_len() and xref not in widgets:
            fields.pdf_array_delete(index)
            active.discard(xref)


def prepare_forms(document: pymupdf.Document, *, flatten: bool) -> bool:
    """Prune deleted-page fields and optionally bake visible widget appearances."""
    catalog_xref = document.pdf_catalog()
    if not flatten and document.xref_get_key(catalog_xref, "AcroForm")[0] == "null":
        return False
    pdf = mupdf.pdf_document_from_fz_document(document.this)
    form = pdf.pdf_load_object(catalog_xref).pdf_dict_gets("AcroForm")
    roots = form.pdf_dict_gets("Fields")
    widgets = {
        xref
        for index in range(document.page_count)
        for xref, kind, _ in document[index].annot_xrefs()
        if kind == pymupdf.PDF_ANNOT_WIDGET
    }
    active: set[int] = set()
    _prune(roots, widgets, active)
    order = form.pdf_dict_gets("CO")
    for index in reversed(range(order.pdf_array_len())):
        if int(order.pdf_array_get(index).pdf_to_num()) not in active:
            order.pdf_array_delete(index)
    fonts = form.pdf_dict_getp("DR/Font")
    embedded = any(
        name.startswith("FormFont")
        and fonts.pdf_dict_gets(name).pdf_dict_gets("Subtype").pdf_to_name() == "Type0"
        for name in (
            str(fonts.pdf_dict_get_key(index).pdf_to_name())
            for index in range(fonts.pdf_dict_len())
        )
    )
    if flatten:
        _flatten(document, widgets)
    elif not roots.pdf_array_len() and form.pdf_dict_gets("XFA").pdf_is_null():
        document.xref_set_key(catalog_xref, "AcroForm", "null")
    return embedded


def _flatten(document: pymupdf.Document, widgets: set[int]) -> None:
    for xref in widgets:
        kind, raw = document.xref_get_key(xref, "F")
        flags = int(raw) if kind == "int" else 0
        if flags & (pymupdf.PDF_ANNOT_IS_HIDDEN | pymupdf.PDF_ANNOT_IS_NO_VIEW):
            document.xref_set_key(xref, "F", str(flags | pymupdf.PDF_ANNOT_IS_HIDDEN))
    for index in range(document.page_count):
        page = document[index]
        if page.rotation and has_widgets(page):
            _materialize_unsigned_signatures(page)
    document.bake(annots=False, widgets=True)
    document.xref_set_key(document.pdf_catalog(), "AcroForm", "null")
    if any(has_widgets(document[index]) for index in range(document.page_count)):
        raise SaveError("save.failed")


def _materialize_unsigned_signatures(page: pymupdf.Page) -> None:
    # MuPDF draws the unsigned-signature marker in the rotated display frame,
    # while bake copies the stored AP. Capture that visible vector drawing in
    # canonical coordinates before baking, only on the output copy.
    native = mupdf.pdf_page_from_fz_page(page.this)
    derotate = mupdf.FzMatrix(*page.derotation_matrix)
    widget = mupdf.pdf_first_widget(native)
    while widget.m_internal:
        raw = mupdf.pdf_annot_obj(widget)
        flags = raw.pdf_dict_gets("F").pdf_to_int()
        if (
            raw.pdf_dict_gets_inheritable("FT").pdf_to_name() == "Sig"
            and raw.pdf_dict_gets_inheritable("V").pdf_is_null()
            and not flags & pymupdf.PDF_ANNOT_IS_HIDDEN
        ):
            bounds = mupdf.fz_transform_rect(mupdf.pdf_bound_annot(widget), derotate)
            drawing = mupdf.fz_new_display_list(bounds)
            device = mupdf.fz_new_list_device(drawing)
            mupdf.pdf_run_annot(widget, device, derotate, mupdf.FzCookie())
            mupdf.fz_close_device(device)
            mupdf.pdf_set_annot_appearance_from_display_list(
                widget, "N", None, mupdf.FzMatrix(), drawing
            )
        widget = mupdf.pdf_next_widget(widget)
