"""Build normal appearance streams without running form actions."""

from dataclasses import dataclass
from math import isfinite
from typing import cast

import pymupdf
from pymupdf import mupdf

from .forms_fonts import AppearanceFont, text_color
from .forms_layout import aligned_x, text_run, wrap
from .forms_model import FieldKind, FieldValue, FormField


@dataclass(frozen=True, slots=True)
class AppearanceBox:
    """Describe the PDF-local dimensions, transform and decoration."""

    width: float
    height: float
    matrix: str
    decoration: str

    @classmethod
    def from_widget(cls, document: pymupdf.Document, field: FormField) -> AppearanceBox:
        """Read the widget's local rotation and border attributes."""
        pdf = mupdf.pdf_document_from_fz_document(document.this)
        raw = pdf.pdf_load_object(field.xref)
        mk = raw.pdf_dict_gets("MK")
        width = field.rect[2] - field.rect[0]
        height = field.rect[3] - field.rect[1]
        rotation = mk.pdf_dict_get_int(mupdf.PDF_ENUM_NAME_R) % 360
        matrix = {
            90: f"0 1 -1 0 {width:f} 0",
            180: f"-1 0 0 -1 {width:f} {height:f}",
            270: f"0 -1 1 0 0 {height:f}",
        }.get(rotation, "1 0 0 1 0 0")
        if rotation in (90, 270):
            width, height = height, width
        decoration = _decorate(raw, mk, width, height)
        return cls(width, height, matrix, decoration)

    def stream(
        self, document: pymupdf.Document, contents: str, resources: str = "<<>>"
    ) -> int:
        """Create a clipped form XObject in the document."""
        xref = document.get_new_xref()
        document.update_object(
            xref,
            f"<< /Type /XObject /Subtype /Form /BBox [0 0 {self.width:f} {self.height:f}] "
            f"/Matrix [{self.matrix}] /Resources {resources} >>",
        )
        document.update_stream(
            xref, f"q\n{self.decoration}\n{contents}\nQ".encode("ascii")
        )
        return int(xref)


def _color(raw: mupdf.PdfObj, *, stroke: bool) -> str:
    count = raw.pdf_array_len()
    operator = {1: "G", 3: "RG", 4: "K"}.get(count)
    if not operator:
        return ""
    values = [raw.pdf_array_get_real(index) for index in range(count)]
    if not all(isfinite(value) for value in values):
        return ""
    operands = " ".join(f"{value:f}" for value in values)
    return f"{operands} {operator if stroke else operator.lower()}"


def _decorate(raw: mupdf.PdfObj, mk: mupdf.PdfObj, width: float, height: float) -> str:
    background = _color(mk.pdf_dict_gets("BG"), stroke=False)
    border = _color(mk.pdf_dict_gets("BC"), stroke=True)
    thickness = float(raw.pdf_dict_getp("BS/W").pdf_to_real())
    if raw.pdf_dict_gets("BS").pdf_is_null():
        thickness = float(raw.pdf_dict_gets("Border").pdf_array_get_real(2))
    result = f"{background} 0 0 {width:f} {height:f} re f" if background else ""
    if border and isfinite(thickness) and 0 < thickness < min(width, height):
        inset = thickness / 2
        result += (
            f"\n{border} {thickness:f} w {inset:f} {inset:f} "
            f"{width - thickness:f} {height - thickness:f} re S"
        )
    return result


def display_value(field: FormField, value: str) -> str:
    """Resolve a choice export value to its display label."""
    return next((label for export, label in field.options if export == value), value)


def _single_line(
    box: AppearanceBox, field: FormField, font: AppearanceFont, text: str, align: int
) -> str:
    advance = font.width(text, 1)
    size = field.font_size or min(box.height * 0.75, (box.width - 4) / max(advance, 1))
    size = max(size, 1)
    y = (box.height - size * (font.font.ascender + font.font.descender)) / 2
    if not field.comb:
        x = aligned_x(font, text, size, box.width, align)
        return f"/{font.name} {size:f} Tf " + text_run(font, text, x, y)
    cell = box.width / field.max_length
    runs = [
        text_run(font, char, cell * index + (cell - font.width(char, size)) / 2, y)
        for index, char in enumerate(text)
    ]
    return f"/{font.name} {size:f} Tf " + "\n".join(runs)


def _rows(
    box: AppearanceBox,
    field: FormField,
    font: AppearanceFont,
    value: FieldValue,
    style: tuple[int, str, int],
) -> str:
    align, color, top = style
    size = field.font_size or 12
    y = box.height - 2 - size * font.font.ascender
    line_height = size * 1.15
    if isinstance(value, str):
        rows = ((line, False) for line in wrap(value, font, size, box.width - 4))
    else:
        rows = (
            (label, export in value) for export, label in field.options[max(0, top) :]
        )
    ops = []
    for label, selected in rows:
        if y + size < 0:
            break
        if selected:
            ops.append(
                f"0.16 0.35 0.65 rg 0 {y - size * 0.24:f} {box.width:f} {line_height:f} re f"
            )
        x = aligned_x(font, label, size, box.width, align)
        ops.append(
            f"BT /{font.name} {size:f} Tf {'1 g' if selected else color} "
            f"{text_run(font, label, x, y)} ET"
        )
        y -= line_height
    return "\n".join(ops)


def write_text_appearance(
    document: pymupdf.Document,
    field: FormField,
    font: AppearanceFont,
    value: FieldValue,
    appearance: str,
) -> int:
    """Create a normal appearance for a text or choice widget."""
    box = AppearanceBox.from_widget(document, field)
    pdf = mupdf.pdf_document_from_fz_document(document.this)
    raw = pdf.pdf_load_object(field.xref)
    align = int(raw.pdf_dict_gets_inheritable("Q").pdf_to_int())
    color = text_color(appearance)
    if isinstance(value, tuple) or field.multiline:
        top = int(raw.pdf_dict_gets_inheritable("TI").pdf_to_int())
        content = _rows(box, field, font, value, (align, color, top))
    else:
        text = display_value(field, value) if field.kind == FieldKind.COMBO else value
        content = f"BT {color} {_single_line(box, field, font, text, align)} ET"
    resources = f"<< /Font << /{font.name} {font.xref} 0 R >> >>"
    return box.stream(document, f"/Tx BMC\n{content}\nEMC", resources)


def button_appearance(
    document: pymupdf.Document, field: FormField, *, checked: bool
) -> int:
    """Draw a fallback button appearance for a missing state."""
    box = AppearanceBox.from_widget(document, field)
    width, height = box.width, box.height
    mark = ""
    if checked and field.kind == FieldKind.RADIO:
        # Four cubic segments approximate the filled radio dot.
        mark = "0 g .75 .5 m .75 .638 .638 .75 .5 .75 c .362 .75 .25 .638 .25 .5 c .25 .362 .362 .25 .5 .25 c .638 .25 .75 .362 .75 .5 c f"
    elif checked:
        mark = "0 G .10 w 1 J 1 j .2 .5 m .42 .27 l .82 .76 l S"
    return box.stream(document, f"{width:f} 0 0 {height:f} 0 0 cm {mark}")


def default_appearance(document: pymupdf.Document, xref: int) -> str:
    """Return the inherited default appearance or the form default."""
    pdf = mupdf.pdf_document_from_fz_document(document.this)
    value = pdf.pdf_load_object(xref).pdf_dict_gets_inheritable("DA")
    if value.pdf_is_string():
        return cast(str, value.pdf_to_text_string())
    kind, fallback = document.xref_get_key(document.pdf_catalog(), "AcroForm/DA")
    return fallback if kind == "string" else "/Helv 0 Tf 0 g"
