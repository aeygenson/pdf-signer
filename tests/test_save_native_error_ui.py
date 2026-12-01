from pathlib import Path

import pymupdf
import pytest
from platform_marks import message_box_title
from PySide6.QtWidgets import QMessageBox
from test_editing_ui import editing_window as editing_window

from pdf_signer.core.document import PdfDocument
from pdf_signer.i18n import tr
from pdf_signer.ui.main_window import MainWindow


@pytest.mark.parametrize("switch_error", [pymupdf.mupdf.FzErrorBase, OSError])
def test_saved_warning_despite_cleanup_error(
    editing_window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    switch_error: type[Exception],
) -> None:
    window = editing_window
    original = window.document
    target = tmp_path / "result.pdf"
    target.write_bytes(b"old")
    warnings = []
    closed = []
    close = PdfDocument.close

    def fail_switch() -> None:
        raise switch_error(1, "viewer reset failed")

    def fail_close(document: PdfDocument) -> None:
        close(document)
        closed.append(document.path)
        raise pymupdf.mupdf.FzErrorBase(1, "cleanup failed")

    def capture(box: QMessageBox) -> int:
        warnings.append((box.icon(), box.windowTitle(), box.text()))
        return 0

    with monkeypatch.context() as patch:
        patch.setattr(window.search_bar, "clear_and_hide", fail_switch)
        patch.setattr(PdfDocument, "close", fail_close)
        patch.setattr(QMessageBox, "exec", capture)
        assert not window.editing.saving.write(target, overwrite=False)

    assert closed == [target]
    assert warnings == [
        (
            QMessageBox.Icon.Warning,
            message_box_title(tr("save.saved_title")),
            tr("save.after_error"),
        )
    ]
    assert window.document is original
    with pymupdf.open(target) as pdf:
        assert pdf.page_count > 0
