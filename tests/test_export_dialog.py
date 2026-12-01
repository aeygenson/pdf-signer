import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialogButtonBox, QLabel, QRadioButton, QWidget
from pytestqt.qtbot import QtBot

from pdf_signer.core.export import ExportFormat
from pdf_signer.i18n import set_language, tr, translator
from pdf_signer.ui.export_dialog import ExportDialog


@pytest.mark.parametrize("language", ["en", "ru"])
def test_export_dialog_choices_and_notes(qtbot: QtBot, language: str) -> None:
    previous = translator.language
    set_language(language)
    try:
        parent = QWidget()
        qtbot.addWidget(parent)
        dialog = ExportDialog(parent)
        dialog.show()
        assert dialog.windowTitle() == tr("export.title")
        assert dialog.selected_format() is ExportFormat.DOCX
        for radio, fmt in zip(
            dialog.findChildren(QRadioButton), ExportFormat, strict=True
        ):
            assert radio.text() == tr(f"export.format.{fmt}")
            radio.click()
            assert dialog.selected_format() is fmt
        notes = dialog.findChildren(QLabel)
        assert {label.text() for label in notes} == {
            tr("export.note"),
            tr("export.whiteout_warning"),
        }
        assert all(label.textFormat() == Qt.TextFormat.PlainText for label in notes)
        buttons = dialog.findChild(QDialogButtonBox)
        assert buttons is not None
        assert {button.text() for button in buttons.buttons()} == {
            tr("export.action"),
            tr("export.cancel"),
        }
    finally:
        set_language(previous)
