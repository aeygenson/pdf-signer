"""Write field values and appearances directly to AcroForm dictionaries."""

from collections.abc import Sequence

import pymupdf
from pymupdf import mupdf

from .forms_appearance import (
    button_appearance,
    default_appearance,
    display_value,
    write_text_appearance,
)
from .forms_fonts import FormFonts, text_color
from .forms_model import FieldChange, FieldKind, FieldValue, FormError, FormField
from .forms_read import radio_selection

_TEXT_KINDS = frozenset((FieldKind.TEXT, FieldKind.COMBO, FieldKind.LIST))


def _name(value: str) -> str:
    # Escape bytes that PDF parsers interpret as delimiters or whitespace.
    escaped = "".join(
        chr(byte)
        if 33 <= byte <= 126 and chr(byte) not in "#%()/<>[]{}"
        else f"#{byte:02X}"
        for byte in value.encode("utf-8")
    )
    return "/" + escaped


def _list_value(
    document: pymupdf.Document, field: FormField, value: tuple[str, ...]
) -> str:
    indexes = [
        index for index, (export, _) in enumerate(field.options) if export in value
    ]
    key = "[" + " ".join(str(index) for index in indexes) + "]"
    document.xref_set_key(field.field_xref, "I", key if indexes else "null")
    if not value:
        return "null"
    if not field.multi_select:
        return pymupdf.get_pdf_str(value[0])
    return (
        "["
        + " ".join(pymupdf.get_pdf_str(field.options[index][0]) for index in indexes)
        + "]"
    )


def _text(
    document: pymupdf.Document,
    widgets: Sequence[FormField],
    value: FieldValue,
    fonts: FormFonts,
    *,
    write_value: bool,
) -> None:
    field = widgets[0]
    if write_value:
        raw = (
            _list_value(document, field, value)
            if isinstance(value, tuple)
            else pymupdf.get_pdf_str(value)
        )
        document.xref_set_key(field.field_xref, "V", raw)
        if field.kind != FieldKind.LIST:
            document.xref_set_key(field.field_xref, "RV", "null")
    if isinstance(value, tuple):
        text = "".join(label for _, label in field.options)
    elif field.kind == FieldKind.COMBO:
        text = display_value(field, value)
    else:
        text = value
    for widget in widgets:
        appearance = default_appearance(document, widget.xref)
        font = fonts.choose(appearance, text)
        ref = write_text_appearance(document, widget, font, value, appearance)
        document.xref_set_key(widget.xref, "AP", f"<< /N {ref} 0 R >>")
        da = f"/{font.name} {widget.font_size:f} Tf {text_color(appearance)}"
        document.xref_set_key(widget.xref, "DA", pymupdf.get_pdf_str(da))
        if widget.xref != field.field_xref:
            document.xref_set_key(field.field_xref, "DA", pymupdf.get_pdf_str(da))


def _button(
    document: pymupdf.Document, widgets: Sequence[FormField], change: FieldChange
) -> None:
    value = str(change.new)
    field = widgets[0]
    selected = change.new_widget
    if field.kind == FieldKind.RADIO and value and selected is None:
        selected = next(
            (widget.xref for widget in widgets if widget.on_state == value), None
        )
    document.xref_set_key(field.field_xref, "V", _name(value or "Off"))
    pdf = mupdf.pdf_document_from_fz_document(document.this)
    for widget in widgets:
        normal = pdf.pdf_load_object(widget.xref).pdf_dict_getp("AP/N")
        _ensure_button_appearances(document, widget, normal)
        checked = value == widget.on_state and (
            field.kind != FieldKind.RADIO or selected == widget.xref
        )
        document.xref_set_key(
            widget.xref, "AS", _name(widget.on_state) if checked else "/Off"
        )
    if field.kind == FieldKind.RADIO:
        _sync_invisible_radios(document, widgets, selected, value)


def _sync_invisible_radios(
    document: pymupdf.Document,
    widgets: Sequence[FormField],
    selected: int | None,
    value: str,
) -> None:
    # A hidden widget can share the selection of a visible radio group.
    visible = {widget.xref for widget in widgets}
    for xref, was_selected in radio_selection(document, widgets[0].field_xref).items():
        checked = bool(value) and xref == selected
        if xref not in visible and was_selected != checked:
            document.xref_set_key(xref, "AS", _name(value) if checked else "/Off")


def _ensure_button_appearances(
    document: pymupdf.Document,
    widget: FormField,
    normal: mupdf.PdfObj,
) -> None:
    on = normal.pdf_dict_gets(widget.on_state)
    off = normal.pdf_dict_gets("Off")
    if on.pdf_is_stream() and off.pdf_is_stream():
        return
    # Replace the normal dictionary so other widgets sharing it retain their streams.
    on_xref = (
        int(on.pdf_to_num())
        if on.pdf_is_stream()
        else button_appearance(document, widget, checked=True)
    )
    off_xref = (
        int(off.pdf_to_num())
        if off.pdf_is_stream()
        else button_appearance(document, widget, checked=False)
    )
    on_state = _name(widget.on_state)
    document.xref_set_key(
        widget.xref,
        "AP",
        f"<< /N << /Off {off_xref} 0 R {on_state} {on_xref} 0 R >> >>",
    )


def _resource_xrefs(document: pymupdf.Document) -> set[int]:
    catalog = document.pdf_catalog()
    result = {catalog}
    for path in ("AcroForm", "AcroForm/DR", "AcroForm/DR/Font"):
        kind, ref = document.xref_get_key(catalog, path)
        if kind == "xref":
            result.add(int(ref.split()[0]))
    return result


def write_changes(
    document: pymupdf.Document,
    fields: Sequence[FormField],
    changes: Sequence[FieldChange],
) -> set[int]:
    """Apply validated changes and restore original objects if any write fails."""
    by_owner: dict[int, list[FormField]] = {}
    for field in fields:
        by_owner.setdefault(field.field_xref, []).append(field)
    catalog = document.pdf_catalog()
    need = document.xref_get_key(catalog, "AcroForm/NeedAppearances") == (
        "bool",
        "true",
    )
    changed = {change.field_xref for change in changes}
    refresh = {
        owner
        for owner, group in by_owner.items()
        if need
        and group[0].kind in _TEXT_KINDS
        and group[0].value
        and owner not in changed
    }
    touched = [field for owner in changed | refresh for field in by_owner[owner]]
    xrefs = (
        _resource_xrefs(document)
        | {field.xref for field in touched}
        | changed
        | refresh
    )
    for owner in changed:
        if by_owner[owner][0].kind == FieldKind.RADIO:
            xrefs.update(radio_selection(document, owner))
    original = {xref: document.xref_object(xref) for xref in xrefs}
    first_new = document.xref_length()
    try:
        fonts = FormFonts(document)
        for change in changes:
            widgets = by_owner[change.field_xref]
            if widgets[0].kind in _TEXT_KINDS:
                _text(document, widgets, change.new, fonts, write_value=True)
            else:
                _button(document, widgets, change)
        for owner in refresh:
            widgets = by_owner[owner]
            _text(document, widgets, widgets[0].value, fonts, write_value=False)
        if need:
            document.xref_set_key(catalog, "AcroForm/NeedAppearances", "false")
    except (RuntimeError, OSError, ValueError, mupdf.FzErrorBase) as error:
        for xref, snapshot in original.items():
            document.update_object(xref, snapshot)
        for xref in range(first_new, document.xref_length()):
            document.update_object(xref, "null")
        raise FormError("form.failed") from error
    return {field.page for field in touched}
