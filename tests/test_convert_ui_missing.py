from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox, QProgressDialog
from test_editing_ui import editing_window as editing_window

from pdf_signer.i18n import tr
from pdf_signer.ui import convert_actions
from pdf_signer.ui.main_window import MainWindow


@pytest.mark.parametrize(
    "key", ["convert.missing", "convert.missing.windows", "convert.missing.macos"]
)
def test_missing_converter_shows_install_hint_without_launching_job(
    editing_window: MainWindow,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    key: str,
) -> None:
    source = tmp_path / "Договор.docx"
    source.write_bytes(b"original")
    window = editing_window
    previous = window.document
    monkeypatch.setattr(convert_actions, "find_converter", lambda _suffix: None)
    monkeypatch.setattr(convert_actions, "missing_converter_key", lambda: key)
    monkeypatch.setattr(window.converting, "convert", pytest.fail)
    messages: list[str] = []

    def show_error(box: QMessageBox) -> int:
        messages.append(box.text())
        return 0

    monkeypatch.setattr(QMessageBox, "exec", show_error)
    assert not window.open_pdf(source)
    assert messages == [tr(key)]
    assert window.findChild(QProgressDialog) is None
    assert window.document is previous
