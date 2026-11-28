from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QFileDialog, QMessageBox

from ..core.bake import bake
from ..core.document import PdfDocument, PdfOpenError
from ..core.save import SaveError, default_save_name, save_pdf
from ..core.whiteout import WhiteoutFallback
from ..i18n import tr

if TYPE_CHECKING:
    from .main_window import MainWindow

Button = QMessageBox.StandardButton


class SaveActions:
    def __init__(self, window: "MainWindow") -> None:
        self.window = window
        for key, handler, shortcut in (("save", self.save, "Ctrl+S"), ("save.as", self.save_as, "Ctrl+Shift+S")):
            action = window._action(key, handler, (shortcut,))
            window.file_menu.insertAction(window.recent_menu.menuAction(), action)
            window.toolbar.insertAction(window.file_slot, action)

    def save(self) -> bool:
        window = self.window
        document = window.document
        if document is None or not window.pages.overlay.finish_text(True):
            return False
        if document.path is None:
            return self.save_as()
        if not self.confirm_overwrite(document.path.name, encrypted=document.was_encrypted):
            return False
        return self.write(document.path, overwrite=True)

    def save_as(self) -> bool:
        window = self.window
        document = window.document
        if document is None or not window.pages.overlay.finish_text(True):
            return False
        while True:
            name, _ = QFileDialog.getSaveFileName(window, tr("save.as").replace("&", ""),
                                                  str(default_save_name(document)), tr("pdf_filter"),
                                                  options=QFileDialog.Option.DontUseNativeDialog)
            if not name:
                return False
            target = Path(name)
            if target.suffix.lower() != ".pdf":
                target = target.with_name(target.name + ".pdf")
                if target.exists() and not self.confirm_overwrite(target.name):
                    continue
            try:
                return self.write(target, overwrite=False)
            except SaveError as error:
                window._open_error(error.key)

    def confirm_overwrite(self, name: str, *, encrypted: bool = False) -> bool:
        message = tr("save.overwrite", name=name) + "\n\n" + tr("whiteout.description")
        if encrypted:
            message += "\n\n" + tr("save.unencrypted")
        return self.confirm(message)

    def confirm(self, message: str) -> bool:
        return QMessageBox.question(self.window, tr("save.title"), message,
                                    Button.Yes | Button.No, Button.No) == Button.Yes

    def write(self, target: Path, *, overwrite: bool) -> bool:
        window = self.window
        document = window.document
        try:
            model = window.pages.overlay.model
            items = tuple(model.items())
            try:
                data = bake(document, items, images=model.images)
            except WhiteoutFallback as fallback:
                pages = ", ".join(str(index + 1) for index in sorted(fallback.pages))
                if not self.confirm(tr("save.whiteout_fallback", pages=pages)):
                    return False
                data = bake(document, items, raster_pages=frozenset(fallback.pages), images=model.images)
            save_pdf(data, target, source=document.path, expected_pages=document.page_count,
                     overwrite=overwrite, decrypted=document.was_encrypted)
        except SaveError as error:
            if error.key == "save.same_file":
                raise
            window._open_error(error.key)
            return False
        try:
            saved = PdfDocument.open(target)
        except PdfOpenError:
            window._open_error("save.reload_failed")
            return False
        window.set_document(saved, index=window.pages.current_page)
        window.settings.add_recent(saved.path)
        window.save_settings()
        window._refresh_recent()
        window.statusBar().showMessage(tr("save.done"), 5000)
        return True

    def confirm_discard(self) -> bool:
        window = self.window
        if not window.pages.overlay.finish_text(True):
            return False
        if window.undo_stack.isClean():
            return True
        choice = QMessageBox.question(window, tr("save.title"), tr("save.unsaved"),
                                      Button.Save | Button.Discard | Button.Cancel, Button.Save)
        return choice == Button.Discard or (choice == Button.Save and self.save())

    def refresh(self) -> None:
        window = self.window
        document = window.document
        window.actions["save.as"].setEnabled(document is not None)
        window.actions["save"].setEnabled(document is not None and
                                          (document.path is None or not window.undo_stack.isClean()))
