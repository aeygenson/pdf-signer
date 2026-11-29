"""Read and validate the form data of a live PDF document."""

import unicodedata
from collections.abc import Sequence
from typing import cast

import pymupdf
from pymupdf import mupdf

from .fonts import has_glyph
from .forms_model import FieldChange, FieldKind, FieldValue, FormError, FormField
from .forms_read import radio_selection, read_fields
from .forms_write import write_changes


class FormDocument:
    """Cache form metadata by source page index."""

    def __init__(self, document: pymupdf.Document) -> None:
        """Bind to the live document without reading all widgets."""
        self._document = document
        self._fields: dict[int, list[FormField]] = {}
        self.xfa = document.xref_get_key(document.pdf_catalog(), "AcroForm/XFA") != (
            "null",
            "null",
        )
        self.can_fill = bool(
            document.permissions & (pymupdf.PDF_PERM_FORM | pymupdf.PDF_PERM_ANNOTATE)
        )

    @property
    def notice(self) -> str | None:
        """Return the translation key for a document-wide restriction."""
        if self.xfa:
            return "form.xfa"
        if not self.can_fill and self.has_fields():
            return "form.no_permission"
        return None

    def has_fields(self) -> bool:
        """Report whether the catalog advertises AcroForm fields."""
        return not self.xfa and bool(self._roots().pdf_array_len())

    def fields(self, source_page: int) -> list[FormField]:
        """Return visible fields on one source page in tab order."""
        if self.xfa:
            return []
        if source_page not in self._fields:
            self._fields[source_page] = read_fields(
                self._document[source_page], can_fill=self.can_fill
            )
        return self._fields[source_page].copy()

    def ordered(self, order: tuple[int, ...]) -> list[FormField]:
        """Return visible fields in the supplied page order."""
        return [field for page in order for field in self.fields(page)]

    def next_field(
        self, order: tuple[int, ...], current: FormField | None, step: int
    ) -> FormField | None:
        """Find an editable tab stop, wrapping at either end."""
        stops: dict[int, FormField] = {}
        for field in self.ordered(order):
            if field.editable:
                key = field.field_xref if field.kind == FieldKind.RADIO else field.xref
                previous = stops.setdefault(key, field)
                if (
                    field.kind == FieldKind.RADIO
                    and field.selected
                    and not previous.selected
                ):
                    stops[key] = field
        ordered = list(stops.values())
        if not ordered:
            return None
        start = -1 if step > 0 else 0
        if current is not None:
            for index, field in enumerate(ordered):
                if field.xref == current.xref or (
                    field.kind == FieldKind.RADIO
                    and field.field_xref == current.field_xref
                ):
                    start = index
                    break
        return ordered[(start + step) % len(ordered)]

    def clean_text(self, field: FormField, text: str) -> tuple[str, bool]:
        """Normalize text and report when input characters were dropped."""
        normalized = unicodedata.normalize("NFC", text.replace("\r\n", "\n"))
        if not field.multiline:
            normalized = normalized.replace("\n", " ")
        cleaned = "".join(
            char
            for char in normalized
            if char == "\n"
            or (not unicodedata.category(char).startswith("C") and has_glyph(char))
        )[: field.max_length]
        return cleaned, cleaned != normalized

    def selected_radio(self, field: FormField) -> int | None:
        """Return the selected widget, including one on a deleted source page."""
        return next(
            (
                xref
                for xref, selected in radio_selection(
                    self._document, field.field_xref
                ).items()
                if selected
            ),
            None,
        )

    def check(self, change: FieldChange) -> None:
        """Validate an edit without mutating the document."""
        self._check(change, restoring=False)

    def _check(self, change: FieldChange, *, restoring: bool) -> None:
        fields = [
            field
            for field in self.ordered(tuple(range(self._document.page_count)))
            if field.field_xref == change.field_xref and field.editable
        ]
        if not fields:
            raise FormError("form.readonly")
        if not restoring:
            _check_value(fields, change.new)
        if (
            not restoring
            and change.new_widget is not None
            and not any(
                field.kind == FieldKind.RADIO
                and field.xref == change.new_widget
                and field.on_state == change.new
                for field in fields
            )
        ):
            raise FormError("form.value_invalid")

    def apply(self, changes: Sequence[FieldChange]) -> set[int]:
        """Write validated edits without changing the source file."""
        return self._apply(changes, restoring=False)

    def restore(self, changes: Sequence[FieldChange]) -> set[int]:
        """Restore values previously read from this document for undo."""
        return self._apply(changes, restoring=True)

    def _apply(self, changes: Sequence[FieldChange], *, restoring: bool) -> set[int]:
        if not changes:
            return set()
        for change in changes:
            self._check(change, restoring=restoring)
        fields = self.ordered(tuple(range(self._document.page_count)))
        pages = write_changes(self._document, fields, changes)
        for page in pages:
            self._fields.pop(page, None)
        return pages

    def _roots(self) -> mupdf.PdfObj:
        pdf = mupdf.pdf_document_from_fz_document(self._document.this)
        catalog = pdf.pdf_load_object(self._document.pdf_catalog())
        return cast("mupdf.PdfObj", catalog.pdf_dict_getp("AcroForm/Fields"))

    def signed_count(self) -> int:
        """Count filled signature fields, including hidden widgets."""
        roots = self._roots()
        pending = [roots.pdf_array_get(index) for index in range(roots.pdf_array_len())]
        visited: set[int] = set()
        count = 0
        while pending:
            field = pending.pop()
            xref = int(field.pdf_to_num())
            if xref and xref in visited:
                continue
            if xref:
                visited.add(xref)
            if (
                field.pdf_dict_gets_inheritable("FT").pdf_to_name() == "Sig"
                and not field.pdf_dict_gets("V").pdf_is_null()
            ):
                count += 1
            kids = field.pdf_dict_gets("Kids")
            pending.extend(
                kids.pdf_array_get(index) for index in range(kids.pdf_array_len())
            )
        return count


def _check_value(fields: list[FormField], value: FieldValue) -> None:
    field = fields[0]
    exports = {export for export, _ in field.options}
    if field.kind == FieldKind.LIST:
        if (
            not isinstance(value, tuple)
            or (len(value) > 1 and not field.multi_select)
            or any(choice not in exports for choice in value)
        ):
            raise FormError("form.value_invalid")
        return
    if not isinstance(value, str):
        raise FormError("form.value_invalid")
    if field.kind in (FieldKind.RADIO, FieldKind.CHECKBOX):
        if value and value not in {widget.on_state for widget in fields}:
            raise FormError("form.value_invalid")
    elif field.kind == FieldKind.COMBO and not field.combo_edit:
        if value not in exports:
            raise FormError("form.value_invalid")
    elif len(value) > field.max_length:
        raise FormError("form.too_long")
    elif any(char != "\n" and not has_glyph(char) for char in value):
        raise FormError("form.unsupported_char")
