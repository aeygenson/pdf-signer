from collections.abc import Callable
from logging import DEBUG
from pathlib import Path
from typing import cast

import pymupdf
import pytest
from form_factory import build_form_pdf

from pdf_signer.core.forms import FormDocument
from pdf_signer.core.forms_model import FieldChange, FieldKind, FormError
from pdf_signer.core.geometry import PageGeometry


def _add_text(page: pymupdf.Page, name: str, x: int, y: int) -> int:
    widget = pymupdf.Widget()
    widget.field_name = name
    widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
    widget.rect = pymupdf.Rect(x, y, x + 70, y + 20)
    widget.text_maxlen = 5
    return int(page.add_widget(widget).xref)


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_form_rect_matches_rotated_widget_on_cropped_page(rotation: int) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=400, height=500)
        _add_text(page, "Sample", 50, 60)
        page.set_cropbox(pymupdf.Rect(20, 30, 380, 460))
        page.set_rotation(rotation)

        (field,) = FormDocument(pdf).fields(0)
        widgets = list(page.widgets())
        (widget,) = widgets
        geometry = PageGeometry(page.cropbox.width, page.cropbox.height, rotation)

        assert geometry.rect_to_display(field.rect) == pytest.approx(
            tuple(widget.rect * page.rotation_matrix)
        )
        assert field.kind == FieldKind.TEXT
        assert field.max_length == 5


def test_form_tab_order_and_hidden_fields() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        right = _add_text(page, "Right", 160, 30)
        left = _add_text(page, "Left", 20, 31)
        hidden = _add_text(page, "Hidden", 20, 61)
        other = _add_text(pdf.new_page(), "Other", 20, 30)
        pdf.xref_set_key(hidden, "F", "32")
        pdf.xref_set_key(pdf.page_xref(0), "Tabs", "/R")

        forms = FormDocument(pdf)
        assert [field.xref for field in forms.ordered((1, 0))] == [other, left, right]
        first = forms.next_field((1, 0), None, 1)
        assert first is not None
        assert first.xref == other
        last = forms.next_field((1, 0), first, -1)
        assert last is not None
        assert last.xref == right


def test_widget_load_error_keeps_other_fields(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    original = cast(
        Callable[[pymupdf.Page, int], pymupdf.Widget], pymupdf.Page.load_widget
    )
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        first = _add_text(page, "First", 20, 30)
        broken = _add_text(page, "Second", 20, 60)
        last = _add_text(page, "Third", 20, 90)

        def load_widget(page: pymupdf.Page, xref: int) -> pymupdf.Widget:
            if xref == broken:
                raise RuntimeError("private form data")
            return original(page, xref)

        monkeypatch.setattr(pymupdf.Page, "load_widget", load_widget)
        with caplog.at_level(DEBUG):
            assert [field.xref for field in FormDocument(pdf).ordered((0,))] == [
                first,
                last,
            ]
        assert "Skipped form widgets: 1" in caplog.text
        assert "private form data" not in caplog.text


def test_form_text_validation_and_xfa_notice() -> None:
    with pymupdf.open() as pdf:
        _add_text(pdf.new_page(), "Sample", 20, 30)
        forms = FormDocument(pdf)
        (field,) = forms.fields(0)
        assert forms.clean_text(field, "АБ\r\nCDE") == ("АБ CD", True)
        forms.check(FieldChange(field.field_xref, "", "АБ"))
        with pytest.raises(FormError, match=r"form\.too_long"):
            forms.check(FieldChange(field.field_xref, "", "123456"))

        pdf.xref_set_key(pdf.pdf_catalog(), "AcroForm/XFA", "[]")
        xfa = FormDocument(pdf)
        assert xfa.notice == "form.xfa"
        assert not xfa.has_fields()
        assert not xfa.fields(0)
        with pytest.raises(FormError, match=r"form\.readonly"):
            xfa.check(FieldChange(field.field_xref, "", "АБ"))


def test_form_permissions_for_user_and_owner(tmp_path: Path) -> None:
    path = tmp_path / "restricted.pdf"
    with pymupdf.open() as pdf:
        _add_text(pdf.new_page(), "Sample", 20, 30)
        pdf.save(
            path,
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            user_pw="reader",
            owner_pw="owner",
            permissions=pymupdf.PDF_PERM_PRINT,
        )
    for password, editable in (("reader", False), ("owner", True)):
        with pymupdf.open(path) as pdf:
            assert pdf.authenticate(password)
            forms = FormDocument(pdf)
            (field,) = forms.fields(0)
            assert field.editable is editable
            assert forms.notice == (None if editable else "form.no_permission")


def test_opening_reading_and_rendering_do_not_run_pdf_open_action() -> None:
    with pymupdf.open() as pdf:
        _add_text(pdf.new_page(), "Sample", 20, 30)
        action = pymupdf.get_pdf_str('this.getField("Sample").value = "12345";')
        pdf.xref_set_key(
            pdf.pdf_catalog(), "OpenAction", f"<< /S /JavaScript /JS {action} >>"
        )
        data = pdf.tobytes()

    with pymupdf.open("pdf", data) as pdf:
        (field,) = FormDocument(pdf).fields(0)
        page = pdf[0]
        page.get_pixmap()
        (rendered_field,) = FormDocument(pdf).fields(0)
        assert field.value == rendered_field.value == ""


@pytest.mark.parametrize("use_sample", [False, True])
def test_form_fixture_has_all_supported_kinds(
    tmp_path: Path, *, use_sample: bool
) -> None:
    if use_sample:
        path = Path(__file__).resolve().parents[1] / "examples" / "sample_form.pdf"
    else:
        path = tmp_path / "form.pdf"
        build_form_pdf(path)
    with pymupdf.open(path) as pdf:
        forms = FormDocument(pdf)
        fields = forms.ordered((0, 1))
        assert {field.kind for field in fields} == set(FieldKind) - {
            FieldKind.UNSUPPORTED
        }
        assert pdf[1].rotation == 90
        assert any(field.multiline for field in fields)
        assert any(field.combo_edit for field in fields)
        radios = [field for field in fields if field.kind == FieldKind.RADIO]
        assert len(radios) == 3
        assert len({field.field_xref for field in radios}) == 1
        assert forms.signed_count() == 0
        signature = next(field for field in fields if field.kind == FieldKind.SIGNATURE)
        pdf.xref_set_key(signature.field_xref, "V", "<< /Type /Sig /Contents <01> >>")
        assert forms.signed_count() == 1
