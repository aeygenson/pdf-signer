import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from pdf_signer.app import create_window, first_file_argument
from pdf_signer.settings import Settings


def test_create_window_shows_window_without_reading_arguments(
    qapp: QApplication, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delattr(sys, "argv")
    settings = Settings()
    window = create_window(qapp, settings)
    qtbot.addWidget(window)
    assert window.isVisible()
    assert window.settings is settings
    assert Settings.load().language == settings.language


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["prog"], None),
        (["prog", "-x", "a.pdf", "b.pdf"], Path("a.pdf")),
        (["prog", "--", "a.pdf"], Path("a.pdf")),
    ],
)
def test_first_file_argument(argv: list[str], expected: Path | None) -> None:
    assert first_file_argument(argv) == expected
