from pathlib import Path

import pymupdf
import pytest
from form_factory import build_form_pdf

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.forms import FormDocument
from pdf_signer.core.forms_model import FieldChange, FieldKind, FormError
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.whiteout import WhiteoutFallback


def _ink(page: pymupdf.Page, rect: pymupdf.Rect) -> int:
    pix = page.get_pixmap(clip=rect, dpi=72)
    return sum(1 for value in pix.samples if value < 100)


@pytest.mark.parametrize("rotation", [0, 90])
def test_cyrillic_value_is_drawn_in_saved_appearance(
    tmp_path: Path, rotation: int
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source, rotation=rotation)
    document = PdfDocument.open(source)
    field = next(f for f in document.forms.fields(0) if f.name == "Single line")
    document.forms.apply([FieldChange(field.field_xref, field.value, "Привет мир")])
    data = bake(document, ())
    document.close()
    with pymupdf.open("pdf", data) as saved:
        widget = next(w for w in saved[0].widgets() if w.field_name == "Single line")
        assert widget.field_value == "Привет мир"
        # the appearance (not /V) must produce visible ink inside the field
        saved.xref_set_key(saved.pdf_catalog(), "AcroForm/NeedAppearances", "false")
        assert _ink(saved[0], widget.rect * saved[0].rotation_matrix) > 50


def test_readonly_and_signature_edits_are_refused() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        ro = pymupdf.Widget()
        ro.field_name = "RO"
        ro.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
        ro.field_flags = pymupdf.PDF_FIELD_IS_READ_ONLY
        ro.rect = pymupdf.Rect(20, 20, 120, 40)
        page.add_widget(ro)
        sig = pymupdf.Widget()
        sig.field_name = "Sig"
        sig.field_type = pymupdf.PDF_WIDGET_TYPE_SIGNATURE
        sig.rect = pymupdf.Rect(20, 60, 120, 90)
        page.add_widget(sig)
        forms = FormDocument(pdf)
        found = {f.kind: f for f in forms.fields(0)}
        assert not found[FieldKind.TEXT].editable
        assert not found[FieldKind.SIGNATURE].editable
        for field in found.values():
            with pytest.raises(FormError):
                forms.apply([FieldChange(field.field_xref, field.value, "x")])
        assert next(w.field_value for w in pdf[0].widgets()) in ("", None)


def test_flatten_after_edit_removes_fields_and_keeps_ink(tmp_path: Path) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source, rotation=270)
    document = PdfDocument.open(source)
    field = next(f for f in document.forms.fields(0) if f.name == "Single line")
    document.forms.apply([FieldChange(field.field_xref, "", "Тест Test")])
    data = bake(document, (), flatten=True)
    document.close()
    with pymupdf.open("pdf", data) as flat:
        assert not any(flat[i].first_widget for i in range(flat.page_count))
        assert flat.xref_get_key(flat.pdf_catalog(), "AcroForm")[0] == "null"
        assert "Test" in flat[0].get_text()


@pytest.mark.parametrize("rotation", [0, 90])
def test_flattened_whiteout_leaves_no_cyrillic_value(
    tmp_path: Path, rotation: int
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source, rotation=rotation)
    document = PdfDocument.open(source)
    field = next(f for f in document.forms.fields(0) if f.name == "Single line")
    marker = "Секретное значение"
    document.forms.apply([FieldChange(field.field_xref, field.value, marker)])
    whiteout = OverlayItem(1, Kind.WHITEOUT, 0, field.rect)
    try:
        data = bake(document, [whiteout], flatten=True)
    except WhiteoutFallback as error:
        data = bake(
            document, [whiteout], raster_pages=frozenset(error.pages), flatten=True
        )
    document.close()
    with pymupdf.open("pdf", data) as saved:
        assert not list(saved[0].widgets())
        assert marker not in saved[0].get_text()
        raw = b"".join(
            saved.xref_stream_raw(x) or b"" for x in range(1, saved.xref_length())
        )
        assert marker.encode("utf-16-be") not in raw
        assert not any(
            marker in saved.xref_object(x) for x in range(1, saved.xref_length())
        )


def test_flatten_drops_appearance_shared_with_other_widget(tmp_path: Path) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    original = source.read_bytes()
    with pymupdf.open(source) as pdf:
        document = PdfDocument(pdf)
        fields = document.forms.fields(0)
        covered, other = fields[0], fields[1]
        document.forms.apply([FieldChange(covered.field_xref, "", "Secret")])
        kind, appearance = pdf.xref_get_key(covered.xref, "AP/N")
        assert kind == "xref"
        pdf.update_stream(int(appearance.split()[0]), b"0 g 5 5 10 10 re f")
        pdf.xref_set_key(other.xref, "AP/D", appearance)
        whiteout = OverlayItem(1, Kind.WHITEOUT, 0, covered.rect)
        data = bake(document, [whiteout], flatten=True)
    with pymupdf.open("pdf", data) as saved:
        assert not list(saved[0].widgets())
        assert not any(
            "5 5 10 10 re" in (saved.xref_stream(x) or b"").decode("latin-1")
            for x in range(1, saved.xref_length())
            if saved.xref_is_stream(x)
        )
    assert source.read_bytes() == original
