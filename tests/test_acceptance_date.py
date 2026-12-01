from datetime import date
from pathlib import Path
from typing import Self

import pymupdf
import pytest
from acceptance_helpers import click_page, save_as
from pytestqt.qtbot import QtBot
from test_editing_ui import editing_window as editing_window

from pdf_signer.core.overlay import Kind
from pdf_signer.ui import tools
from pdf_signer.ui.main_window import MainWindow
from pdf_signer.ui.settings_dialog import SettingsDialog


class FixedDate(date):
    @classmethod
    def today(cls) -> Self:
        return cls(2026, 12, 7)


def test_date_format_change_is_used_in_saved_pdf(
    editing_window: MainWindow,
    qtbot: QtBot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(tools, "date", FixedDate)
    window = editing_window
    window.editing.tools.actions[Kind.DATE].trigger()
    click_page(window, qtbot, 0, 70, 130)
    dialog = SettingsDialog(window.settings, window)
    qtbot.addWidget(dialog)
    formats = dialog.date_settings.formats
    formats.setCurrentIndex(formats.findData("dmy"))
    window.editing.tools.actions[Kind.DATE].trigger()
    click_page(window, qtbot, 0, 70, 180)
    target = tmp_path / "dates.pdf"
    save_as(window, target, monkeypatch)
    with pymupdf.open(target) as saved:
        assert {"2026-12-07", "07.12.2026"} <= {
            word[4] for word in saved[0].get_text("words")
        }
