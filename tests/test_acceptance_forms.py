from pathlib import Path

import pymupdf
import pytest
from acceptance_helpers import save_as
from test_forms_ui import window as window

from pdf_signer.core.forms_model import FieldChange
from pdf_signer.ui.main_window import MainWindow


def test_form_widget_values_survive_save_as(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    document = window.document
    assert document is not None
    assert document.path is not None
    source = document.path
    original = source.read_bytes()
    expected = {
        "Single line": "Hello Привет",
        "Check box": "Yes",
        "Choose an option": "Two",
    }
    fields = [
        field
        for field in document.forms.ordered(document.order)
        if field.name in expected
    ]
    document.forms.apply(
        [
            FieldChange(field.field_xref, field.value, expected[field.name])
            for field in fields
        ]
    )
    target = tmp_path / "filled.pdf"
    save_as(window, target, monkeypatch)
    with pymupdf.open(target) as saved:
        actual = {
            widget.field_name: widget.field_value
            for page in saved
            for widget in page.widgets()
            if widget.field_name in expected
        }
    assert actual == expected
    assert source.read_bytes() == original
