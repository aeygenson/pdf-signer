from pathlib import Path

import pytest
from conftest import PdfFactory
from pytestqt.qtbot import QtBot

from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow


def test_thumbnail_size_limits(
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    window = MainWindow(Settings())
    qtbot.addWidget(window)
    window.show()
    assert window.open_pdf(pdf_factory(count=5))
    view = window.thumbnails.view
    for _ in range(60):
        window.actions["larger_thumbnails"].trigger()
    assert view.iconSize().width() == 400
    for _ in range(120):
        window.actions["smaller_thumbnails"].trigger()
    assert view.iconSize().width() == 100
    window.pages.go_to(3)
    qtbot.waitUntil(lambda: window.thumbnails.model.current_row == 3)
    assert window.thumbnails.model.index(3).data() == "4"
