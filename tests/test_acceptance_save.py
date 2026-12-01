import os
from hashlib import sha256
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox
from test_editing_ui import editing_window as editing_window

from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.undo import AddItem
from pdf_signer.i18n import tr
from pdf_signer.ui.main_window import MainWindow


def test_failed_save_preserves_open_source(
    editing_window: MainWindow, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    window = editing_window
    document = window.document
    assert document is not None
    source = document.path
    assert source is not None
    original = sha256(source.read_bytes()).digest()
    model = window.pages.editing_overlay.model
    window.undo_stack.push(
        AddItem(model, OverlayItem(1, Kind.CHECK, 0, (40, 120, 58, 138)))
    )
    before = set(tmp_path.iterdir())
    messages = []

    def reject_replace(*_args: object, **_kwargs: object) -> None:
        raise OSError("replacement refused")

    def capture(box: QMessageBox) -> int:
        messages.append(box.text())
        return 0

    monkeypatch.setattr(
        window.editing.saving, "confirm_overwrite", lambda *_a, **_kw: True
    )
    monkeypatch.setattr(QMessageBox, "exec", capture)
    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", reject_replace)
        assert not window.editing.saving.save()
    assert messages == [tr("save.failed")]
    assert sha256(source.read_bytes()).digest() == original
    assert set(tmp_path.iterdir()) == before
    assert window.document is document
    assert not window.undo_stack.isClean()
