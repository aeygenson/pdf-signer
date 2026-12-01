from pathlib import Path

import pymupdf
import pytest
from acceptance_helpers import click_page, save_as
from pytestqt.qtbot import QtBot
from test_editing_ui import editing_window as editing_window

from pdf_signer.core.fonts import ASCENT
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.undo import AddItem
from pdf_signer.library.hand_fonts import fonts_for
from pdf_signer.library.model import INITIALS, SIGNATURE
from pdf_signer.library.render_typed import render_typed
from pdf_signer.ui.main_window import MainWindow


def _place_library_items(window: MainWindow, qtbot: QtBot) -> None:
    library = window.editing.library
    first, second = library.people()
    for person, kind, text, x, y in (
        (first, SIGNATURE, "Alex Smith", 105, 265),
        (first, INITIALS, "AS", 280, 265),
        (second, SIGNATURE, "Иван Петров", 105, 330),
        (second, INITIALS, "ИП", 280, 330),
    ):
        font, *_ = fonts_for(text)
        png = render_typed(text, font, "blue")
        assert png is not None
        item = library.add_item(person.id, kind, png, label=text, source="typed")
        assert window.editing.tools.arm_signature(item.id)
        click_page(window, qtbot, 0, x, y)


def test_overlays_keep_pdf_position_and_size(
    editing_window: MainWindow,
    qtbot: QtBot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    window = editing_window
    model = window.pages.editing_overlay.model
    expected = (
        OverlayItem(1, Kind.TEXT, 0, (60, 80, 160, 100), text="Hello", size=11),
        OverlayItem(2, Kind.TEXT, 0, (60, 115, 160, 140), text="Привет", size=18),
        OverlayItem(3, Kind.DATE, 0, (60, 155, 160, 175), text="2026-12-07", size=14),
        OverlayItem(4, Kind.CHECK, 0, (60, 190, 80, 210)),
    )
    for item in expected:
        window.undo_stack.push(AddItem(model, item))
    _place_library_items(window, qtbot)
    placed = [item.rect for item in model.items() if item.kind is Kind.SIGNATURE]
    assert len(placed) == 4
    target = tmp_path / "overlays.pdf"
    save_as(window, target, monkeypatch)
    with pymupdf.open(target) as saved:
        page = saved[0]
        spans = {
            span["text"]: span
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
        }
        for item in expected[:3]:
            span = spans[item.text]
            x, y, _, _ = item.rect
            assert span["origin"] == pytest.approx((x, y + item.size * ASCENT), abs=1)
            assert span["size"] == pytest.approx(item.size, abs=0.01)
        (check,) = page.get_drawings()
        assert tuple(check["rect"]) == pytest.approx((63, 194, 77, 206), abs=1)
        baked = [tuple(image["bbox"]) for image in page.get_image_info()]
        for actual, rect in zip(baked, placed, strict=True):
            assert actual == pytest.approx(rect, abs=1)
