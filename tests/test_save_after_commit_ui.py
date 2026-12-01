from pathlib import Path

import pymupdf
import pytest
from platform_marks import message_box_title, posix_only
from PySide6.QtWidgets import QMessageBox
from test_editing_ui import editing_window as editing_window
from test_fsutil_post_commit import fail_directory_close

from pdf_signer.core.document import PdfDocument, PdfOpenError
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.undo import AddItem
from pdf_signer.i18n import set_language, tr, translator
from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow


@pytest.mark.parametrize("language", ["en", "ru"])
@pytest.mark.parametrize("stage", ["reload", "switch", "settings", "recent"])
def test_post_save_warning(
    editing_window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    language: str,
    stage: str,
) -> None:
    window = editing_window
    original = window.document
    model = window.pages.editing_overlay.model
    item = OverlayItem(1, Kind.CHECK, 0, (40, 100, 60, 120))
    window.undo_stack.push(AddItem(model, item))
    target = tmp_path / "result.pdf"
    target.write_bytes(b"old")
    warnings = []

    def capture(box: QMessageBox) -> int:
        warnings.append((box.icon(), box.windowTitle(), box.text(), len(box.buttons())))
        return 0

    def reload_failure(_path: Path) -> PdfDocument:
        raise PdfOpenError("error.open_pdf")

    def fail(*_args: object, **_kwargs: object) -> None:
        raise OSError("private path")

    refresh_recent = window._refresh_recent
    refresh_count = 0

    def recent_failure() -> None:
        nonlocal refresh_count
        refresh_count += 1
        if refresh_count == 2:
            fail()
        refresh_recent()

    previous = translator.language
    set_language(language)
    try:
        warning = "save.reload_failed" if stage == "reload" else "save.after_error"
        with monkeypatch.context() as patch:
            patch.setattr(QMessageBox, "exec", capture)
            if stage == "reload":
                patch.setattr(PdfDocument, "open", reload_failure)
            elif stage == "switch":
                patch.setattr(window, "set_document", fail)
            elif stage == "settings":
                patch.setattr(Settings, "save", fail)
            else:
                patch.setattr(window, "_refresh_recent", recent_failure)
            assert window.editing.saving.write(target, overwrite=False) == (
                stage in {"settings", "recent"}
            )
        assert warnings == [
            (
                QMessageBox.Icon.Warning,
                message_box_title(tr("save.saved_title")),
                tr(warning),
                1,
            )
        ]
        with pymupdf.open(target) as pdf:
            assert pdf[0].get_drawings()
        if stage in {"reload", "switch"}:
            assert window.document is original
            assert model.get(item.id) == item
        else:
            assert window.document is not None
            assert window.document.path == target
    finally:
        window.undo_stack.setClean()
        set_language(previous)


@posix_only("Directory descriptors are used on POSIX")
def test_close_error_still_shows_save_success(
    editing_window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = editing_window
    target = tmp_path / "result.pdf"
    target.write_bytes(b"old")

    def unexpected(_box: QMessageBox) -> int:
        pytest.fail("Unexpected save dialog")

    with monkeypatch.context() as patch:
        patch.setattr(QMessageBox, "exec", unexpected)
        fail_directory_close(patch, target.parent)
        assert window.editing.saving.write(target, overwrite=False)
    assert window.statusBar().currentMessage() == tr("save.done")
    with pymupdf.open(target) as pdf:
        assert pdf.page_count > 0
