from collections.abc import Iterator
from pathlib import Path

import pymupdf
import pytest
from PySide6.QtWidgets import QMessageBox
from pytestqt.qtbot import QtBot

from pdf_signer.core.overlay import Kind
from pdf_signer.i18n import set_language
from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow

Button = QMessageBox.StandardButton

EXPECTED = {
    "en": ("removes the text and images under it", "traces may remain"),
    "ru": ("удаляет текст и изображения под ней", "могут остаться следы"),
}


@pytest.fixture
def window(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[MainWindow]:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    win = MainWindow(Settings(language="en"))
    qtbot.addWidget(win)
    path = tmp_path / "in.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((50, 50), "hello")
        pdf.save(path)
    win.show()
    assert win.open_pdf(path)
    yield win
    set_language("en")


@pytest.mark.parametrize("language", ["en", "ru"])
def test_tooltip_and_overwrite_prompt_state_the_narrowed_promise(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch, language: str
) -> None:
    window.settings.language = language
    set_language(language)
    action = window.editing.tools.actions[Kind.WHITEOUT]
    for fragment in EXPECTED[language]:
        assert fragment in action.toolTip()
        assert fragment in action.statusTip()
    for other in (Kind.TEXT, Kind.CHECK):
        assert (
            EXPECTED[language][0] not in window.editing.tools.actions[other].toolTip()
        )
    shown: list[str] = []

    def decline(_parent: object, _title: object, text: str, *_args: object) -> Button:
        shown.append(text)
        return Button.No

    monkeypatch.setattr(QMessageBox, "question", decline)
    assert window.editing.saving.save() is False
    assert len(shown) == 1
    for fragment in EXPECTED[language]:
        assert fragment in shown[0]
    assert "in.pdf" in shown[0]
    assert "completely" not in shown[0].lower()
    assert "полностью" not in shown[0].lower()
