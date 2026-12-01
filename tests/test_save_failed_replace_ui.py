import os
from pathlib import Path

import pytest
from platform_marks import message_box_title
from PySide6.QtWidgets import QMessageBox
from test_editing_ui import editing_window as editing_window

from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.undo import AddItem
from pdf_signer.i18n import set_language, tr, translator
from pdf_signer.ui.main_window import MainWindow


@pytest.mark.parametrize("language", ["en", "ru"])
def test_failed_replacement_keeps_target_and_says_failed(
    editing_window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    language: str,
) -> None:
    window = editing_window
    original = window.document
    model = window.pages.editing_overlay.model
    item = OverlayItem(1, Kind.CHECK, 0, (40, 100, 60, 120))
    window.undo_stack.push(AddItem(model, item))
    target = tmp_path / "result.pdf"
    target.write_bytes(b"old")
    shown = []

    def capture(box: QMessageBox) -> int:
        shown.append((box.windowTitle(), box.text()))
        return 0

    def deny(*_args: object, **_kwargs: object) -> None:
        raise OSError("denied")

    previous = translator.language
    set_language(language)
    try:
        with monkeypatch.context() as patch:
            patch.setattr(QMessageBox, "exec", capture)
            patch.setattr(os, "replace", deny)
            assert not window.editing.saving.write(target, overwrite=True)
        assert shown == [(message_box_title(tr("error.title")), tr("save.failed"))]
        assert tr("save.failed") != tr("save.after_error")
        assert target.read_bytes() == b"old"
        assert not [p for p in tmp_path.iterdir() if p.suffix == ".tmp"]
        assert window.document is original
        assert model.get(item.id) == item
        assert not window.undo_stack.isClean()
    finally:
        window.undo_stack.setClean()
        set_language(previous)
