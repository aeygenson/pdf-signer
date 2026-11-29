from pathlib import Path

import pymupdf
import pytest
from form_factory import build_form_pdf
from PySide6.QtGui import QUndoStack

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.forms import FormDocument
from pdf_signer.core.forms_model import FieldChange, FieldKind, FieldValue, FormError
from pdf_signer.core.forms_undo import ChangeFields


def test_form_edits_round_trip_through_normal_save(tmp_path: Path) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    original = source.read_bytes()
    document = PdfDocument.open(source)
    fields = document.forms.ordered(document.order)
    values: dict[str, FieldValue] = {
        "Single line": "Hello Привет",
        "Multiple lines": "Latin\nКириллица",  # noqa: RUF001  # PY-PRJ-3: Exercise Cyrillic input.
        "Five characters": "Latin",
        "Choose an option": "Two",
        "Choose or type": "Свой",
        "List": ("Beta",),
        "Check box": "Yes",
    }
    changes = [
        FieldChange(field.field_xref, field.value, values[field.name])
        for field in fields
        if field.name in values
    ]
    radio = next(field for field in fields if field.on_state == "Second")
    changes.append(
        FieldChange(
            radio.field_xref, radio.value, radio.on_state, new_widget=radio.xref
        )
    )
    assert document.forms.apply(changes) == {0, 1}
    with pymupdf.open("pdf", bake(document, ())) as saved:
        forms = FormDocument(saved)
        assert forms.has_fields()
        for field in forms.ordered((0, 1)):
            if field.name in values:
                assert field.value == values[field.name]
                if field.kind not in (FieldKind.CHECKBOX, FieldKind.RADIO):
                    kind, ref = saved.xref_get_key(field.xref, "AP/N")
                    assert kind == "xref"
                    assert saved.xref_stream(int(ref.split()[0]))
            if field.kind == FieldKind.RADIO:
                assert field.selected == (field.on_state == "Second")
        unicode, _, latin, *_ = forms.fields(0)
        assert "DejaVu" in _font(saved, unicode.xref)
        assert _font(saved, latin.xref) == "/Helvetica"
    assert source.read_bytes() == original
    document.close()


def _font(document: pymupdf.Document, widget: int) -> str:
    _, ref = document.xref_get_key(widget, "AP/N")
    xref = int(ref.split()[0])
    _, appearance = document.xref_get_key(widget, "DA")
    name = appearance.split()[0]
    _, ref = document.xref_get_key(xref, f"Resources/Font{name}")
    _, base_font = document.xref_get_key(int(ref.split()[0]), "BaseFont")
    return str(base_font)


@pytest.mark.parametrize("hide_previous", [False, True])
def test_same_state_radio_undo_restores_exact_widget(
    tmp_path: Path, *, hide_previous: bool
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    with pymupdf.open(source) as pdf:
        before = FormDocument(pdf)
        radios = [field for field in before.fields(0) if field.kind == FieldKind.RADIO]
        for field in radios:
            _, appearance = pdf.xref_get_key(field.xref, f"AP/N/{field.on_state}")
            pdf.xref_set_key(field.xref, "AP/N", f"<< /Yes {appearance} >>")
            pdf.xref_set_key(field.xref, "AS", "/Off")
        first, second, _ = radios
        pdf.xref_set_key(first.xref, "AS", "/Yes")
        pdf.xref_set_key(first.field_xref, "V", "/Yes")
        if hide_previous:
            pdf.xref_set_key(first.xref, "F", "32")
        forms = FormDocument(pdf)
        assert forms.selected_radio(second) == first.xref
        stack = QUndoStack()
        errors: list[str] = []
        stack.push(
            ChangeFields(
                forms,
                [FieldChange(first.field_xref, "Yes", "Yes", first.xref, second.xref)],
                lambda _pages: None,
                errors.append,
            )
        )
        assert _selected_radios(forms) == [second.xref]
        assert pdf.xref_get_key(first.xref, "AS") == ("name", "/Off")
        assert not stack.isClean()
        stack.undo()
        assert _selected_radios(forms) == ([] if hide_previous else [first.xref])
        assert pdf.xref_get_key(first.xref, "AS") == ("name", "/Yes")
        assert stack.isClean()
        stack.redo()
        assert _selected_radios(forms) == [second.xref]
        assert not errors


def _selected_radios(forms: FormDocument) -> list[int]:
    return [
        field.xref
        for field in forms.fields(0)
        if field.kind == FieldKind.RADIO and field.selected
    ]


def test_need_appearances_is_rebuilt_without_executing_actions(tmp_path: Path) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    with pymupdf.open(source) as pdf:
        catalog = pdf.pdf_catalog()
        forms = FormDocument(pdf)
        first, second, third, *_ = forms.fields(0)
        pdf.xref_set_key(second.field_xref, "V", pymupdf.get_pdf_str("Предыдущее"))
        pdf.xref_set_key(catalog, "AcroForm/NeedAppearances", "true")
        source_code = 'this.getField("Five characters").value = "12345";'
        action = pymupdf.get_pdf_str(source_code)
        script = f"<< /S /JavaScript /JS {action} >>"
        pdf.xref_set_key(first.field_xref, "AA", f"<< /C {script} >>")
        pdf.xref_set_key(catalog, "OpenAction", script)
        pdf.xref_set_key(
            catalog, "Names", f"<< /JavaScript << /Names [(test) {script}] >> >>"
        )
        document = PdfDocument(pdf)
        document.forms.apply([FieldChange(first.field_xref, "", "Latin")])
        document.delete(1)
        with pymupdf.open("pdf", bake(document, ())) as saved:
            forms = FormDocument(saved)
            edited, rebuilt, unchanged, *_ = forms.fields(0)
            assert rebuilt.value == "Предыдущее"
            assert "DejaVu" in _font(saved, rebuilt.xref)
            assert unchanged.value == third.value == ""
            assert saved.xref_get_key(
                saved.pdf_catalog(), "AcroForm/NeedAppearances"
            ) == ("bool", "false")
            expected = source_code
            assert saved.xref_get_key(edited.field_xref, "AA/C/JS") == (
                "string",
                expected,
            )
            assert saved.xref_get_key(saved.pdf_catalog(), "OpenAction/JS") == (
                "string",
                expected,
            )
            assert (
                action
                in saved.xref_get_key(saved.pdf_catalog(), "Names/JavaScript/Names")[1]
            )


def test_invalid_batch_leaves_all_fields_unmodified(tmp_path: Path) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    with pymupdf.open(source) as pdf:
        forms = FormDocument(pdf)
        first, _, limited, *_ = forms.fields(0)
        with pytest.raises(FormError, match=r"form\.too_long"):
            forms.apply(
                [
                    FieldChange(first.field_xref, "", "Valid"),
                    FieldChange(limited.field_xref, "", "Too long"),
                ]
            )
        assert forms.fields(0)[0].value == first.value


def test_partial_write_failure_restores_objects(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    with pymupdf.open(source) as pdf:
        forms = FormDocument(pdf)
        first, second, *_ = forms.fields(0)
        original = pdf.xref_set_key

        def fail_second(xref: int, key: str, value: str) -> None:
            if xref == second.field_xref and key == "V":
                raise ValueError("injected")
            original(xref, key, value)

        monkeypatch.setattr(pdf, "xref_set_key", fail_second)
        with pytest.raises(FormError, match=r"form\.failed"):
            forms.apply(
                [
                    FieldChange(first.field_xref, "", "Привет"),
                    FieldChange(second.field_xref, "", "Latin"),
                ]
            )
        assert [field.value for field in FormDocument(pdf).fields(0)[:2]] == ["", ""]
        assert pdf.xref_get_key(pdf.pdf_catalog(), "AcroForm/DR")[0] == "null"
