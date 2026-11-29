"""Read AcroForm metadata without invoking widget actions."""

import logging
from dataclasses import replace
from math import isfinite

import pymupdf
from pymupdf import mupdf

from .forms_model import (
    COMB,
    COMBO,
    EDIT,
    FILE_SELECT,
    MAX_VALUE_CHARS,
    MULTI_SELECT,
    MULTILINE,
    NO_TOGGLE_OFF,
    PASSWORD,
    PUSH_BUTTON,
    RADIO,
    READ_ONLY,
    FieldKind,
    FieldValue,
    FormField,
)
from .geometry import Rect

log = logging.getLogger(__name__)


def _kind(field_type: str, flags: int) -> FieldKind:
    match field_type:
        case "Tx":
            return (
                FieldKind.UNSUPPORTED
                if flags & (PASSWORD | FILE_SELECT)
                else FieldKind.TEXT
            )
        case "Btn":
            if flags & PUSH_BUTTON:
                return FieldKind.UNSUPPORTED
            return FieldKind.RADIO if flags & RADIO else FieldKind.CHECKBOX
        case "Ch":
            return FieldKind.COMBO if flags & COMBO else FieldKind.LIST
        case "Sig":
            return FieldKind.SIGNATURE
        case _:
            return FieldKind.UNSUPPORTED


def widget_rect(page: pymupdf.Page, raw: mupdf.PdfObj) -> Rect | None:
    """Return canonical bounds for a valid, focus-sized widget rectangle."""
    if raw.pdf_array_len() != 4:
        return None
    left = page.cropbox.x0
    top = page.mediabox.y1 - page.cropbox.y0
    box = raw.pdf_to_rect()
    coords = box.x0 - left, top - box.y1, box.x1 - left, top - box.y0
    if not all(map(isfinite, coords)):
        return None
    x0, y0, x1, y1 = coords
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None
    return coords


def _options(raw: mupdf.PdfObj) -> tuple[tuple[str, str], ...]:
    options = []
    for index in range(raw.pdf_array_len()):
        option = raw.pdf_array_get(index)
        if option.pdf_is_string():
            value = option.pdf_to_text_string()
            options.append((value, value))
        elif option.pdf_array_len() == 2:
            options.append(
                (
                    option.pdf_array_get_text_string(0),
                    option.pdf_array_get_text_string(1),
                )
            )
    return tuple(options)


def _value(raw: mupdf.PdfObj, kind: FieldKind) -> FieldValue:
    if kind == FieldKind.LIST:
        if raw.pdf_is_string():
            return (raw.pdf_to_text_string(),)
        return tuple(
            raw.pdf_array_get_text_string(index) for index in range(raw.pdf_array_len())
        )
    if kind in (FieldKind.CHECKBOX, FieldKind.RADIO):
        name = str(raw.pdf_to_name())
        return "" if name == "Off" else name
    return str(raw.pdf_to_text_string()) if raw.pdf_is_string() else ""


def _button_state(raw: mupdf.PdfObj, kind: FieldKind) -> str:
    if kind not in (FieldKind.CHECKBOX, FieldKind.RADIO):
        return ""
    normal = raw.pdf_dict_getp("AP/N")
    if not normal.pdf_is_stream():
        for index in range(normal.pdf_dict_len()):
            state = str(normal.pdf_dict_get_key(index).pdf_to_name())
            if state != "Off":
                return state
    state = str(raw.pdf_dict_gets("AS").pdf_to_name())
    return state if state and state != "Off" else "Yes"


def radio_selection(document: pymupdf.Document, owner: int) -> dict[int, bool]:
    """Read all radio widget states, including members that cannot be focused."""
    pdf = mupdf.pdf_document_from_fz_document(document.this)
    raw = pdf.pdf_load_object(owner)
    kids = raw.pdf_dict_gets("Kids")
    widgets = [kids.pdf_array_get(index) for index in range(kids.pdf_array_len())]
    if not widgets:
        return {owner: _selected(raw)}
    return {
        int(widget.pdf_to_num()): _selected(widget)
        for widget in widgets
        if widget.pdf_is_indirect()
        and widget.pdf_dict_gets("Subtype").pdf_to_name() == "Widget"
    }


def _selected(raw: mupdf.PdfObj) -> bool:
    return str(raw.pdf_dict_gets("AS").pdf_to_name()) not in ("", "Off")


def _owner(pdf: mupdf.PdfDocument, xref: int, raw: mupdf.PdfObj) -> int:
    # An unnamed widget kid shares its value with its terminal field.
    parent = raw.pdf_dict_gets("Parent")
    seen = {xref}
    while not raw.pdf_dict_gets("T").pdf_is_string() and parent.pdf_is_indirect():
        candidate = int(parent.pdf_to_num())
        if candidate in seen:
            break
        seen.add(candidate)
        xref = candidate
        raw = pdf.pdf_load_object(candidate)
        parent = raw.pdf_dict_gets("Parent")
    return xref


def _read_field(
    page: pymupdf.Page,
    pdf: mupdf.PdfDocument,
    widget: pymupdf.Widget,
    *,
    can_fill: bool,
) -> FormField | None:
    raw = pdf.pdf_load_object(widget.xref)
    field_type = str(raw.pdf_dict_gets_inheritable("FT").pdf_to_name())
    rect = widget_rect(page, raw.pdf_dict_gets("Rect"))
    if not field_type or rect is None or raw.pdf_dict_gets("F").pdf_to_int() & 34:
        return None
    flags = int(raw.pdf_dict_gets_inheritable("Ff").pdf_to_int())
    max_length = int(raw.pdf_dict_gets_inheritable("MaxLen").pdf_to_int())
    font_size = float(widget.text_fontsize or 0)
    kind = _kind(field_type, flags)
    return FormField(
        xref=widget.xref,
        field_xref=_owner(pdf, widget.xref, raw),
        page=page.number,
        rect=rect,
        kind=kind,
        name=str(widget.field_name or ""),
        editable=can_fill
        and not flags & READ_ONLY
        and kind not in (FieldKind.SIGNATURE, FieldKind.UNSUPPORTED),
        multiline=bool(flags & MULTILINE),
        max_length=min(MAX_VALUE_CHARS, max_length)
        if max_length > 0
        else MAX_VALUE_CHARS,
        comb=bool(flags & COMB and max_length > 0),
        combo_edit=bool(flags & EDIT),
        multi_select=bool(flags & MULTI_SELECT),
        options=_options(raw.pdf_dict_gets_inheritable("Opt")),
        on_state=_button_state(raw, kind),
        value=_value(raw.pdf_dict_gets_inheritable("V"), kind),
        font_size=font_size if isfinite(font_size) and font_size > 0 else 0,
        order=0,
        selected=kind in (FieldKind.CHECKBOX, FieldKind.RADIO) and _selected(raw),
        no_toggle_off=bool(flags & NO_TOGGLE_OFF),
    )


def _sort(fields: list[FormField], axis: int) -> list[FormField]:
    bands: list[list[FormField]] = []
    for field in sorted(fields, key=lambda entry: entry.rect[axis]):
        if not bands or field.rect[axis] - bands[-1][0].rect[axis] > 2:
            bands.append([])
        bands[-1].append(field)
    return [
        field
        for band in bands
        for field in sorted(band, key=lambda entry: entry.rect[1 - axis])
    ]


def read_fields(page: pymupdf.Page, *, can_fill: bool) -> list[FormField]:
    """Return visible widgets in the page's tab order."""
    document = page.parent
    pdf = mupdf.pdf_document_from_fz_document(document.this)
    fields = []
    skipped = 0
    try:
        annotations = page.annot_xrefs()
    except ValueError, RuntimeError, mupdf.FzErrorBase:
        # If the annotation list itself cannot be read, this page has no tab stops.
        log.debug("Skipped form widget enumeration on one page")
        return []
    for xref, kind, _ in annotations:
        if kind != pymupdf.PDF_ANNOT_WIDGET:
            continue
        try:
            widget = page.load_widget(xref)
        except ValueError, RuntimeError, mupdf.FzErrorBase:
            skipped += 1
            continue
        if not isinstance(widget, pymupdf.Widget):
            skipped += 1
            continue
        try:
            field = _read_field(page, pdf, widget, can_fill=can_fill)
        except ValueError, RuntimeError, mupdf.FzErrorBase:
            skipped += 1
            continue
        if field is not None:
            fields.append(field)
    if skipped:
        log.debug("Skipped form widgets: %d", skipped)
    tabs = document.xref_get_key(page.xref, "Tabs")
    if tabs in (("name", "/R"), ("name", "/C")):
        fields = _sort(fields, int(tabs[1] == "/R"))
    return [replace(field, order=index) for index, field in enumerate(fields)]
