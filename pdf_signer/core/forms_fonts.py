"""Select and embed fonts for AcroForm appearances."""

import re
from dataclasses import dataclass
from typing import cast

import pymupdf
from pymupdf import mupdf

from .fonts import overlay_font_path

_STANDARD = {
    "Helv": "Helvetica",
    "HeBo": "Helvetica-Bold",
    "HeOb": "Helvetica-Oblique",
    "HeBI": "Helvetica-BoldOblique",
    "Cour": "Courier",
    "CoBo": "Courier-Bold",
    "CoOb": "Courier-Oblique",
    "CoBI": "Courier-BoldOblique",
    "TiRo": "Times-Roman",
    "TiBo": "Times-Bold",
    "TiIt": "Times-Italic",
    "TiBI": "Times-BoldItalic",
}
_DA = re.compile(r"/([^\s/]+)\s+[-+.\d]+\s+Tf")
_COLOR = re.compile(r"(?<!\S)((?:[+-]?(?:\d*\.\d+|\d+)\s+){1,4})(g|rg|k)\b")


@dataclass(frozen=True, slots=True)
class AppearanceFont:
    """Pair a PDF resource with the metrics and encoding used in its stream."""

    name: str
    xref: int
    font: pymupdf.Font
    unicode: bool

    def width(self, value: str, size: float) -> float:
        """Return the text advance in points."""
        return cast(float, self.font.text_length(value, fontsize=size))

    def encode(self, value: str) -> str:
        """Return a PDF hex string using character codes for this font."""
        if self.unicode:
            data = b"".join(
                int(self.font.has_glyph(ord(char), fallback=False)).to_bytes(2, "big")
                for char in value
            )
        else:
            data = value.encode("cp1252")
        return f"<{data.hex()}>"


def text_color(appearance: str) -> str:
    """Return the last valid fill color operator in a default appearance."""
    for match in reversed(list(_COLOR.finditer(appearance))):
        operands, operator = match.groups()
        if len(operands.split()) == {"g": 1, "rg": 3, "k": 4}[operator]:
            return f"{operands}{operator}"
    return "0 g"


class FormFonts:
    """Share embedded resources across widgets in one write transaction."""

    def __init__(self, document: pymupdf.Document) -> None:
        """Bind to the copy that owns the font resources."""
        self.document = document
        self.pdf = mupdf.pdf_document_from_fz_document(document.this)
        self.form = self.pdf.pdf_load_object(document.pdf_catalog()).pdf_dict_gets(
            "AcroForm"
        )
        self.fonts: dict[str, AppearanceFont] = {}
        self.resource_owner = self.form.pdf_dict_gets("DR").pdf_dict_gets("Font")

    def choose(self, appearance: str, text: str) -> AppearanceFont:
        """Keep a compatible standard font or embed the bundled Unicode font."""
        match = _DA.search(appearance)
        name = match[1] if match else "Helv"
        base = str(
            self.resource_owner.pdf_dict_gets(name)
            .pdf_dict_gets("BaseFont")
            .pdf_to_name()
        )
        standard = _STANDARD.get(base or name, base or name)
        if standard not in _STANDARD.values() or not _win_ansi(text):
            standard = ""
        if standard not in self.fonts:
            self.fonts[standard] = self._embed(standard)
        return self.fonts[standard]

    def _embed(self, standard: str) -> AppearanceFont:
        if standard:
            font = pymupdf.Font(fontname=standard)
            ref = mupdf.pdf_add_simple_font(
                self.pdf, font.this, mupdf.PDF_SIMPLE_ENCODING_LATIN
            )
        else:
            font = pymupdf.Font(fontfile=str(overlay_font_path()))
            ref = mupdf.pdf_add_cid_font(self.pdf, font.this)
        if self.resource_owner.pdf_is_null():
            resources = self.form.pdf_dict_gets("DR")
            if resources.pdf_is_null():
                resources = self.form.pdf_dict_puts_dict("DR", 1)
            self.resource_owner = resources.pdf_dict_puts_dict("Font", 1)
        name = "FormFont"
        while not self.resource_owner.pdf_dict_gets(name).pdf_is_null():
            name += "x"
        self.resource_owner.pdf_dict_puts(name, ref)
        return AppearanceFont(name, int(ref.pdf_to_num()), font, not standard)


def _win_ansi(text: str) -> bool:
    try:
        text.encode("cp1252")
    except UnicodeEncodeError:
        return False
    return True
