from pathlib import Path

import pymupdf
import pytest
from acceptance_helpers import click_page, save_as
from conftest import PdfFactory
from pytestqt.qtbot import QtBot

from pdf_signer.library.imaging import make_png
from pdf_signer.library.model import SIGNATURE
from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow


@pytest.mark.parametrize("row", [1, 3], ids=["90", "270"])
def test_rotated_placement_and_page_edits_survive_save(
    row: int,
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = pdf_factory(count=4)
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    window.show()
    assert window.open_pdf(source)
    library = window.editing.library
    png = make_png(bytes([255]) * 36000, 600, 60, (0, 0, 0))
    signature = library.add_item("p_me", SIGNATURE, png, label="Sample", source="scan")
    window.pages.go_to(row)
    assert window.editing.tools.arm_signature(signature.id)
    click_page(window, qtbot, row, 220, 180)
    with pymupdf.open(source) as original:
        expected = pymupdf.Point(220, 180) * original[row].derotation_matrix
    window.editing.pages.rotate(90)
    window.pages.go_to(0)
    window.editing.pages.delete()
    target = tmp_path / "edited.pdf"
    save_as(window, target, monkeypatch)
    with pymupdf.open(target) as saved:
        assert saved.page_count == 3
        assert saved[row - 1].rotation == (row * 90 + 90) % 360
        assert "Page 2" in saved[0].get_text()
        (image,) = saved[row - 1].get_image_info()
        x0, y0, x1, y1 = image["bbox"]
        assert ((x0 + x1) / 2, (y0 + y1) / 2) == pytest.approx(tuple(expected), abs=1)
