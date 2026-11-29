from pathlib import Path

import pymupdf
import pytest
from form_factory import build_form_pdf

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.forms_model import FieldChange
from pdf_signer.core.save import SaveError


@pytest.mark.parametrize("flatten", [False, True])
@pytest.mark.parametrize(
    ("style", "target"),
    [
        ("array", 0),
        ("array", 1),
        ("direct", 0),
        ("direct", 1),
        ("indirect", 0),
        ("indirect", 1),
        ("script_chain", 1),
    ],
)
def test_opening_destination_after_page_delete(
    tmp_path: Path, style: str, target: int, *, flatten: bool
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    original = source.read_bytes()
    with pymupdf.open(source) as pdf:
        document = PdfDocument(pdf)
        field = document.forms.fields(0)[0]
        marker = "Deleted field value"
        document.forms.apply([FieldChange(field.field_xref, "", marker)])
        destination = f"[{pdf.page_xref(target)} 0 R /Fit]"
        action = destination
        if style != "array":
            action = f"<< /S /GoTo /D {destination} >>"
        if style == "indirect":
            action_xref = pdf.get_new_xref()
            pdf.update_object(action_xref, action)
            action = f"{action_xref} 0 R"
        if style == "script_chain":
            action = f"<< /S /JavaScript /JS (void 0) /Next {action} >>"
        pdf.xref_set_key(pdf.pdf_catalog(), "OpenAction", action)
        document.delete(0)
        with pymupdf.open("pdf", bake(document, (), flatten=flatten)) as saved:
            assert saved.page_count == 1
            assert (
                sum(
                    saved.xref_get_key(xref, "Type") == ("name", "/Page")
                    for xref in range(1, saved.xref_length())
                )
                == 1
            )
            assert all(
                marker not in saved.xref_object(xref)
                for xref in range(1, saved.xref_length())
            )
            catalog = saved.pdf_catalog()
            kind, value = saved.xref_get_key(catalog, "OpenAction")
            if target == 0:
                assert kind == "null"
            else:
                expected = f"[{saved.page_xref(0)} 0 R/Fit]"
                if style == "array":
                    assert value == expected
                elif style == "script_chain":
                    assert saved.xref_get_key(catalog, "OpenAction/JS") == (
                        "string",
                        "void 0",
                    )
                    assert saved.xref_get_key(catalog, "OpenAction/Next/D") == (
                        "array",
                        expected,
                    )
                else:
                    assert saved.xref_get_key(catalog, "OpenAction/D") == (
                        "array",
                        expected,
                    )
    assert source.read_bytes() == original


@pytest.mark.parametrize("flatten", [False, True])
def test_save_refuses_opening_action_with_retained_deleted_page(
    tmp_path: Path, *, flatten: bool
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    original = source.read_bytes()
    with pymupdf.open(source) as pdf:
        pdf.xref_set_key(
            pdf.pdf_catalog(),
            "OpenAction",
            f"<< /S /JavaScript /JS (void 0) "
            f"/Next << /S /GoTo /D [{pdf.page_xref(0)} 0 R /Fit] >> >>",
        )
        document = PdfDocument(pdf)
        document.delete(0)
        with pytest.raises(SaveError, match=r"save\.retained_deleted_page"):
            bake(document, (), flatten=flatten)
    assert source.read_bytes() == original


@pytest.mark.parametrize("retain", ["widget", "value"])
@pytest.mark.parametrize("flatten", [False, True])
def test_save_refuses_detached_deleted_field_payload(
    tmp_path: Path, retain: str, *, flatten: bool
) -> None:
    source = tmp_path / "form.pdf"
    build_form_pdf(source)
    with pymupdf.open(source) as pdf:
        document = PdfDocument(pdf)
        field = document.forms.fields(0)[0]
        pdf.xref_set_key(field.xref, "P", "null")
        value = pdf.get_new_xref()
        pdf.update_object(value, pymupdf.get_pdf_str("Deleted field value"))
        pdf.xref_set_key(field.field_xref, "V", f"{value} 0 R")
        detached = field.xref if retain == "widget" else value
        pdf.xref_set_key(
            pdf.pdf_catalog(),
            "OpenAction",
            f"<< /S /ResetForm /Fields [{detached} 0 R] >>",
        )
        document.delete(0)
        with pytest.raises(SaveError, match=r"save\.retained_deleted_page"):
            bake(document, (), flatten=flatten)
