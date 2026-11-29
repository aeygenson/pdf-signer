from pathlib import Path

import pymupdf
from form_factory import build_form_pdf

from pdf_signer.core.forms import FormDocument
from pdf_signer.core.forms_model import FieldChange, FieldKind


def test_multiselect_writes_exports_and_selection_indexes(tmp_path: Path) -> None:
    source = tmp_path / "choices.pdf"
    build_form_pdf(source)
    with pymupdf.open(source) as pdf:
        field = next(
            field
            for field in FormDocument(pdf).fields(0)
            if field.kind == FieldKind.LIST
        )
        pdf.xref_set_key(
            field.field_xref, "Ff", str(pymupdf.PDF_CH_FIELD_IS_MULTI_SELECT)
        )
        pdf.xref_set_key(
            field.field_xref,
            "Opt",
            "[[(alpha) (First)] [(beta) (Second)] [(gamma) (Third)]]",
        )
        forms = FormDocument(pdf)
        forms.apply([FieldChange(field.field_xref, (), ("gamma", "alpha"))])
        assert pdf.xref_get_key(field.field_xref, "I") == ("array", "[0 2]")
        with pymupdf.open("pdf", pdf.tobytes()) as reopened:
            updated = next(
                field
                for field in FormDocument(reopened).fields(0)
                if field.kind == FieldKind.LIST
            )
            assert updated.multi_select
            assert updated.options == (
                ("alpha", "First"),
                ("beta", "Second"),
                ("gamma", "Third"),
            )
            assert updated.value == ("alpha", "gamma")


def test_button_generates_missing_on_stream(tmp_path: Path) -> None:
    source = tmp_path / "button.pdf"
    build_form_pdf(source)
    with pymupdf.open(source) as pdf:
        field = next(
            field
            for field in FormDocument(pdf).fields(0)
            if field.kind == FieldKind.CHECKBOX
        )
        pdf.xref_set_key(field.xref, "AP/N/Yes", "null")
        forms = FormDocument(pdf)
        forms.apply([FieldChange(field.field_xref, "", "Yes")])
        assert pdf.xref_get_key(field.xref, "AS") == ("name", "/Yes")
        kind, ref = pdf.xref_get_key(field.xref, "AP/N/Yes")
        assert kind == "xref"
        assert b" l " in pdf.xref_stream(int(ref.split()[0]))


def test_rotated_widget_and_same_length_strings_render_differently(
    tmp_path: Path,
) -> None:
    source = tmp_path / "rotate.pdf"
    build_form_pdf(source)
    with pymupdf.open(source) as pdf:
        forms = FormDocument(pdf)
        field = forms.fields(0)[0]
        pdf.xref_set_key(field.xref, "MK/R", "90")
        bounds = pymupdf.Rect(field.rect)
        empty = pdf[0].get_pixmap(clip=bounds).samples
        forms.apply([FieldChange(field.field_xref, "", "ABCD")])
        latin = pdf[0].get_pixmap(clip=bounds).samples
        forms.apply([FieldChange(field.field_xref, "ABCD", "ЖЮЩФ")])
        cyrillic = pdf[0].get_pixmap(clip=bounds).samples
        _, appearance = pdf.xref_get_key(field.xref, "AP/N")
        assert pdf.xref_get_key(int(appearance.split()[0]), "Matrix") == (
            "array",
            "[0 1 -1 0 400 0]",
        )
        assert len({empty, latin, cyrillic}) == 3
