from pathlib import Path

import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox, QPushButton
from pytestqt.qtbot import QtBot

from pdf_signer.i18n import set_language, tr, translator
from pdf_signer.library import migrate
from pdf_signer.library.imaging import make_png
from pdf_signer.library.model import SIGNATURE
from pdf_signer.library.store import Library
from pdf_signer.ui.library_dialog import LibraryDialog


def _button(dialog: LibraryDialog, key: str) -> QPushButton:
    return next(
        button
        for button in dialog.findChildren(QPushButton)
        if button.text() == tr(key)
    )


@pytest.mark.parametrize("language", ["en", "ru"])
def test_export_and_import_buttons(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, qtbot: QtBot, language: str
) -> None:
    original = translator.language
    set_language(language)
    try:
        source = Library(tmp_path / "source")
        png = make_png(bytes([255, 0]) * 300, 600, 1, (0, 0, 0))
        source.add_item("p_me", SIGNATURE, png, label="Sample", source="scan")
        target = Library(tmp_path / "target")
        source_dialog, target_dialog = LibraryDialog(source), LibraryDialog(target)
        qtbot.addWidget(source_dialog)
        qtbot.addWidget(target_dialog)
        path = tmp_path / "bundle.json"
        messages: list[str] = []
        calls: list[str] = []

        def question(
            _widget: LibraryDialog, _title: str, message: str, *_args: object
        ) -> QMessageBox.StandardButton:
            messages.append(message)
            return QMessageBox.StandardButton.Yes

        def info(_widget: LibraryDialog, _title: str, message: str) -> None:
            messages.append(message)

        def save_dialog(*_args: object) -> tuple[str, str]:
            calls.append("save")
            return str(path), ""

        monkeypatch.setattr(QMessageBox, "question", question)
        monkeypatch.setattr(QMessageBox, "information", info)
        monkeypatch.setattr(QMessageBox, "warning", info)
        monkeypatch.setattr(QFileDialog, "getSaveFileName", save_dialog)
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: (str(path), ""))
        _button(source_dialog, "library.export").click()
        assert calls == ["save"]
        assert path.is_file()
        _button(target_dialog, "library.import").click()
        assert target_dialog.items.count() == 1
        assert messages == [
            tr("library.export_warning"),
            tr("library.exported"),
            tr("library.imported", n=1, m=0),
        ]
        (item,) = target.items()
        assert target.png_bytes(item.id) == png
        path.write_bytes(b"invalid")
        _button(target_dialog, "library.import").click()
        assert messages[-1] == tr("library.import_invalid")
        assert target.items() == [item]
    finally:
        set_language(original)


def test_cancelled_dialogs_have_no_effect(
    tmp_path: Path, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    library = Library(tmp_path)
    dialog = LibraryDialog(library)
    qtbot.addWidget(dialog)
    pickers: list[str] = []

    def cancel_picker(*_args: object) -> tuple[str, str]:
        pickers.append("picker")
        return "", ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", cancel_picker)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", cancel_picker)
    monkeypatch.setattr(
        QMessageBox, "question", lambda *_: QMessageBox.StandardButton.No
    )
    _button(dialog, "library.export").click()
    assert not pickers
    monkeypatch.setattr(
        QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Yes
    )
    _button(dialog, "library.export").click()
    _button(dialog, "library.import").click()
    assert pickers == ["picker", "picker"]
    assert not library.items()


@pytest.mark.parametrize("state", ["corrupt", "degraded"])
def test_buttons_are_disabled_when_library_is_read_only(
    tmp_path: Path, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    if state == "corrupt":
        (tmp_path / "library.sqlite3").write_bytes(b"broken")
        key = "library.open_corrupt"
    else:
        (tmp_path / "library.json").write_bytes(b"{}")
        key = "library.migration_failed"

        def fail(*_args: object) -> None:
            raise PermissionError

        monkeypatch.setattr(migrate, "_publish", fail)
    library = Library(tmp_path)
    dialog = LibraryDialog(library)
    qtbot.addWidget(dialog)
    assert not _button(dialog, "library.export").isEnabled()
    assert not _button(dialog, "library.import").isEnabled()
    assert _button(dialog, "library.close").isEnabled()
    assert dialog.hint.text() == tr(key)
