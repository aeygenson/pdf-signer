from logging import DEBUG
from pathlib import Path

import pymupdf
import pytest
from form_factory import build_form_pdf

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.forms import FormDocument
from pdf_signer.core.forms_model import FieldChange, FieldKind, FormError
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.save import SaveError
from pdf_signer.core.whiteout import WhiteoutFallback


@pytest.mark.parametrize("state", ["R", "D", "nested", None])
def test_flattened_whiteout_audits_vector_appearance(
    tmp_path: Path, state: str | None
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    original = source.read_bytes()
    with pymupdf.open(source) as pdf:
        page = pdf[0]
        annotation = page.add_rect_annot(pymupdf.Rect(10, 10, 30, 30))
        document = PdfDocument(pdf)
        field = document.forms.fields(0)[0]
        document.forms.apply([FieldChange(field.field_xref, "", "L")])
        kind, appearance = pdf.xref_get_key(field.xref, "AP/N")
        assert kind == "xref"
        appearance_xref = int(appearance.split()[0])
        pdf.update_stream(
            appearance_xref,
            b"0 g 5 5 m 5 18 l 8 18 l 8 8 l 15 8 l 15 5 l h f",
        )
        if state == "nested":
            leaf = pdf.get_new_xref()
            pdf.update_object(leaf, pdf.xref_object(appearance_xref))
            pdf.update_stream(leaf, b"0 g 2 2 4 9 re f")
            pdf.xref_set_key(
                appearance_xref, "Resources/XObject", f"<< /Leaf {leaf} 0 R >>"
            )
            appearance = f"{leaf} 0 R"
            state = "R"
        whiteout = OverlayItem(1, Kind.WHITEOUT, 0, field.rect)
        if state is None:
            with pymupdf.open("pdf", bake(document, [whiteout], flatten=True)) as flat:
                assert not list(flat[0].widgets())
                assert flat.xref_object(appearance_xref) in ("", "null")
        else:
            pdf.xref_set_key(annotation.xref, f"AP/{state}", appearance)
            with pytest.raises(SaveError, match=r"save\.retained_content"):
                bake(document, [whiteout], flatten=True)
    assert source.read_bytes() == original


def _signed(document: pymupdf.Document, field: int) -> None:
    document.xref_set_key(
        field,
        "V",
        "<< /Type /Sig /Contents <DEADBEEF> /Filter /Adobe.PPKLite "
        "/SubFilter /adbe.pkcs7.detached /ByteRange [0 10 20 30] >>",
    )


@pytest.mark.parametrize("rotation", [0, 90])
def test_flatten_preserves_visible_pixels_and_hides_no_view(
    tmp_path: Path, rotation: int
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source, rotation=rotation)
    with pymupdf.open(source) as pdf:
        document = PdfDocument(pdf)
        first, second, *_ = document.forms.fields(0)
        document.forms.apply(
            [
                FieldChange(first.field_xref, "", "Привет Latin"),
                FieldChange(second.field_xref, "", "Do not draw"),
            ]
        )
        pdf.xref_set_key(second.xref, "F", "32")
        document.delete(1)
        expected = pdf[0].get_pixmap().samples
        with pymupdf.open("pdf", bake(document, (), flatten=True)) as flat:
            assert not list(flat[0].widgets())
            assert flat.xref_get_key(flat.pdf_catalog(), "AcroForm") == ("null", "null")
            assert "Do not draw" not in flat[0].get_text()
            actual = flat[0].get_pixmap().samples
            assert len(expected) == len(actual)
            assert (
                sum(abs(a - b) for a, b in zip(expected, actual, strict=True))
                / len(actual)
                <= 2
            )
            assert (
                sum(abs(a - b) > 40 for a, b in zip(expected, actual, strict=True))
                / len(actual)
                <= 0.005
            )


def test_signed_field_is_unchanged_when_saving(tmp_path: Path) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    with pymupdf.open(source) as pdf:
        document = PdfDocument(pdf)
        signature = next(
            field
            for field in document.forms.fields(1)
            if field.kind == FieldKind.SIGNATURE
        )
        assert document.forms.signed_count() == 0
        _signed(pdf, signature.field_xref)
        assert document.forms.signed_count() == 1
        before = pdf.xref_get_key(signature.field_xref, "V")
        with pytest.raises(FormError, match=r"form\.readonly"):
            document.forms.apply([FieldChange(signature.field_xref, "", "text")])
        document.delete(0)
        with pymupdf.open("pdf", bake(document, ())) as saved:
            forms = FormDocument(saved)
            saved_signature = next(
                field for field in forms.fields(0) if field.kind == FieldKind.SIGNATURE
            )
            assert saved_signature.rect == signature.rect
            assert saved.xref_get_key(saved_signature.field_xref, "V") == before
            assert forms.signed_count() == 1


def test_rotated_unsigned_signature_appearance_survives_flatten(tmp_path: Path) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    document = PdfDocument.open(source)
    with (
        pymupdf.open("pdf", bake(document, ())) as ordinary,
        pymupdf.open("pdf", bake(document, (), flatten=True)) as flat,
    ):
        before = ordinary[1].get_pixmap().samples
        after = flat[1].get_pixmap().samples
        assert (
            sum(abs(a - b) > 40 for a, b in zip(before, after, strict=True))
            / len(before)
            <= 0.005
        )
        assert not list(flat[1].widgets())
    document.close()


def test_whiteout_fails_safely_with_widgets_and_flattens_without_value(
    tmp_path: Path,
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    original = source.read_bytes()
    with pymupdf.open(source) as pdf:
        signature = pymupdf.Widget()
        signature.field_name = "Other signature"
        signature.field_type = pymupdf.PDF_WIDGET_TYPE_SIGNATURE
        signature.rect = pymupdf.Rect(50, 10, 120, 25)
        pdf[0].add_widget(signature)
        document = PdfDocument(pdf)
        field = document.forms.fields(0)[0]
        marker = "Covered private value"
        document.forms.apply([FieldChange(field.field_xref, "", marker)])
        whiteout = OverlayItem(1, Kind.WHITEOUT, 0, field.rect)
        with pytest.raises(SaveError, match=r"save\.whiteout_form"):
            bake(document, [whiteout])
        assert source.read_bytes() == original
        artwork = OverlayItem(2, Kind.TEXT, 0, field.rect, text="On top")
        try:
            data = bake(document, [whiteout, artwork], flatten=True)
        except WhiteoutFallback as error:
            data = bake(
                document,
                [whiteout, artwork],
                raster_pages=frozenset(error.pages),
                flatten=True,
            )
        with pymupdf.open("pdf", data) as saved:
            assert not list(saved[0].widgets())
            assert "On top" in saved[0].get_text()
            assert marker not in saved[0].get_text()
            assert not any(
                marker in saved.xref_object(xref)
                for xref in range(1, saved.xref_length())
            )
        assert source.read_bytes() == original


def test_deleting_all_field_pages_removes_form_catalog(tmp_path: Path) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    with pymupdf.open(source) as pdf:
        pdf.new_page()
        document = PdfDocument(pdf)
        document.set_order((2,))
        with pymupdf.open("pdf", bake(document, ())) as saved:
            assert not list(saved[0].widgets())
            assert saved.xref_get_key(saved.pdf_catalog(), "AcroForm")[0] == "null"


@pytest.mark.parametrize("reference", ["field", "value"])
def test_flattened_whiteout_rejects_retained_vector_field(
    tmp_path: Path, reference: str
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source, rotation=90)
    original = source.read_bytes()
    with pymupdf.open(source) as pdf:
        document = PdfDocument(pdf)
        field = document.forms.fields(0)[0]
        document.forms.apply([FieldChange(field.field_xref, "", "Sample value")])
        kind, appearance = pdf.xref_get_key(field.xref, "AP/N")
        assert kind == "xref"
        pdf.update_stream(int(appearance.split()[0]), b"0 g 5 5 10 10 re f")
        retained = field.field_xref
        if reference == "value":
            retained = pdf.get_new_xref()
            pdf.update_object(retained, pymupdf.get_pdf_str("Sample value"))
            pdf.xref_set_key(field.field_xref, "V", f"{retained} 0 R")
        pdf.xref_set_key(
            pdf.pdf_catalog(),
            "OpenAction",
            f"<< /S /ResetForm /Fields [{retained} 0 R] >>",
        )
        whiteout = OverlayItem(1, Kind.WHITEOUT, 0, field.rect)
        with pytest.raises(SaveError, match=r"save\.retained_content"):
            bake(document, [whiteout], flatten=True)
        assert source.read_bytes() == original


def test_deleting_one_page_prunes_only_its_kid_from_shared_field(
    tmp_path: Path,
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    with pymupdf.open(source) as pdf:
        forms = FormDocument(pdf)
        first, second, *_ = forms.fields(0)
        page = pdf[1]
        catalog = pdf.pdf_catalog()
        pdf.xref_set_key(
            first.field_xref, "Kids", f"[{first.xref} 0 R {second.xref} 0 R]"
        )
        pdf.xref_set_key(second.xref, "Parent", f"{first.field_xref} 0 R")
        _, annots = pdf.xref_get_key(page.xref, "Annots")
        pdf.xref_set_key(page.xref, "Annots", f"[{annots[1:-1]} {second.xref} 0 R]")
        pdf.xref_set_key(second.xref, "P", f"{page.xref} 0 R")
        page_one = pdf[0]
        _, annots = pdf.xref_get_key(page_one.xref, "Annots")
        remaining = annots[1:-1].replace(f" {second.xref} 0 R", "", 1)
        pdf.xref_set_key(page_one.xref, "Annots", f"[{remaining}]")
        _, roots = pdf.xref_get_key(catalog, "AcroForm/Fields")
        pdf.xref_set_key(
            catalog,
            "AcroForm/Fields",
            roots.replace(f" {second.field_xref} 0 R", "", 1),
        )
        data = pdf.tobytes()
    with pymupdf.open("pdf", data) as fixture:
        document = PdfDocument(fixture)
        document.forms.apply([FieldChange(first.field_xref, "", "Shared")])
        document.delete(0)
        data = bake(document, ())
    with pymupdf.open("pdf", data) as saved:
        shared = next(
            field for field in FormDocument(saved).fields(0) if field.name == first.name
        )
        assert shared.value == "Shared"
        assert saved.xref_get_key(shared.field_xref, "Kids") == (
            "array",
            f"[{shared.xref} 0 R]",
        )
        assert saved.xref_get_key(shared.xref, "P") == (
            "xref",
            f"{saved.page_xref(0)} 0 R",
        )


def test_edit_and_save_do_not_log_form_data(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    caplog.set_level(DEBUG)
    with pymupdf.open(source) as pdf:
        field = FormDocument(pdf).fields(0)[0]
        marker_name = "Private field name marker"
        marker_value = "Private field value marker"
        pdf.xref_set_key(field.field_xref, "T", pymupdf.get_pdf_str(marker_name))
        document = PdfDocument(pdf)
        assert document.forms.fields(0)[0].name == marker_name
        document.forms.apply([FieldChange(field.field_xref, "", marker_value)])
        bake(document, ())
        bake(document, (), flatten=True)
    assert marker_name not in caplog.text
    assert marker_value not in caplog.text
