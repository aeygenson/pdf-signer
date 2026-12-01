from hashlib import sha256
from pathlib import Path

import pymupdf
import pytest
from acceptance_helpers import click_page
from PySide6.QtWidgets import QFileDialog
from pytestqt.qtbot import QtBot
from test_convert_libreoffice import _WORD, _make_document
from test_convert_libreoffice import libreoffice as libreoffice
from test_editing_ui import editing_window as editing_window

from pdf_signer.core import converter_find
from pdf_signer.core.converter_find import Converter
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.undo import AddItem
from pdf_signer.library.hand_fonts import fonts_for
from pdf_signer.library.model import SIGNATURE
from pdf_signer.library.render_typed import render_typed
from pdf_signer.ui.main_window import MainWindow


@pytest.mark.parametrize("extension", ["docx", "odt"])
def test_writer_document_opens_and_saves_signed_pdf(
    extension: str,
    libreoffice: Converter,
    editing_window: MainWindow,
    qtbot: QtBot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Keep the real discovery and conversion path for LibreOffice even on hosts
    # where Word or Pages would normally take priority.
    monkeypatch.setattr(converter_find, "native_converters", lambda _probe: [])
    source = _make_document(libreoffice, tmp_path, extension)
    original = sha256(source.read_bytes()).digest()
    window = editing_window
    errors: list[str] = []
    monkeypatch.setattr(window, "_open_error", errors.append)
    assert window.open_pdf(source)
    qtbot.waitUntil(lambda: not window.converting.busy, timeout=60_000)
    assert not errors
    assert window.document is not None
    assert window.document.converted_from == source

    model = window.pages.editing_overlay.model
    window.undo_stack.push(
        AddItem(
            model, OverlayItem(1, Kind.TEXT, 0, (80, 180, 200, 210), text="Согласовано")
        )
    )
    library = window.editing.library
    font, *_ = fonts_for("Alex Smith")
    png = render_typed("Alex Smith", font, "blue")
    assert png is not None
    signature = library.add_item(
        "p_me", SIGNATURE, png, label="Alex Smith", source="typed"
    )
    assert window.editing.tools.arm_signature(signature.id)
    click_page(window, qtbot, 0, 100, 240)
    target = source.with_name(f"{source.stem}_signed.pdf")

    def choose(*args: object, **_kwargs: object) -> tuple[str, str]:
        assert args[2] == str(target)
        return str(target), ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
    window.actions["save"].trigger()
    with pymupdf.open(target) as saved:
        assert {_WORD, "Согласовано"} <= {
            word[4] for word in saved[0].get_text("words")
        }
        assert len(saved[0].get_images()) == 1
    assert sha256(source.read_bytes()).digest() == original
