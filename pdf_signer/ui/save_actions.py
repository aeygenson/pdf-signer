"""Coordinate PDF save dialogs, verification, and document reload."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pymupdf
from PySide6.QtWidgets import QFileDialog, QMessageBox

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument, PdfOpenError
from pdf_signer.core.save import SaveError, default_save_name, save_pdf
from pdf_signer.core.whiteout import WhiteoutFallback
from pdf_signer.i18n import tr

if TYPE_CHECKING:
    from .main_window import MainWindow

Button = QMessageBox.StandardButton
log = logging.getLogger(__name__)
_POST_SAVE_ERRORS = (OSError, ValueError, RuntimeError, pymupdf.mupdf.FzErrorBase)


class SaveActions:
    """Dispatch save commands for the active document."""

    def __init__(self, window: MainWindow) -> None:
        """Insert the save actions into the window's menu and toolbar."""
        self.window = window
        self._operation_depth = 0
        for key, handler, shortcut in (
            ("save", self.save, "Ctrl+S"),
            ("save.as", self.save_as, "Ctrl+Shift+S"),
        ):
            action = window._action(key, handler, (shortcut,))
            window.file_menu.insertAction(window.recent_menu.menuAction(), action)
            window.toolbar.insertAction(window.file_slot, action)

    @property
    def document_operation_active(self) -> bool:
        """Return whether a document operation is still on the UI stack."""
        return self._operation_depth > 0

    @contextmanager
    def document_operation(self) -> Iterator[None]:
        """Keep OS file-open delivery out of a document operation's nested loops."""
        self._operation_depth += 1
        try:
            yield
        finally:
            self._operation_depth -= 1

    def save(self) -> bool:
        """Save the current edits to the existing PDF after confirmation."""
        with self.document_operation():
            return self._save()

    def _save(self) -> bool:
        window = self.window
        document = window.document
        if document is None or not window.editing.finish_edits():
            return False
        if document.path is None:
            return self.save_as()
        if not self.confirm_overwrite(
            document.path.name, encrypted=document.was_encrypted
        ):
            return False
        return self.write(document.path, overwrite=True)

    def save_as(self, *, flatten: bool = False) -> bool:
        """Prompt for and save to a new PDF path."""
        with self.document_operation():
            return self._save_as(flatten=flatten)

    def _save_as(self, *, flatten: bool) -> bool:
        window = self.window
        document = window.document
        if document is None or not window.editing.finish_edits():
            return False
        while True:
            name, _ = QFileDialog.getSaveFileName(
                window,
                tr("form.flatten" if flatten else "save.as").replace("&", ""),
                str(
                    default_save_name(
                        document,
                        "_flat" if flatten else "_signed",
                        edited=not window.undo_stack.isClean(),
                    )
                ),
                tr("pdf_filter"),
                options=QFileDialog.Option.DontUseNativeDialog,
            )
            if not name:
                return False
            target = Path(name)
            if target.suffix.lower() != ".pdf":
                target = target.with_name(target.name + ".pdf")
                if target.exists() and not self.confirm_overwrite(target.name):
                    continue
            try:
                return self.write(target, overwrite=False, flatten=flatten)
            except SaveError as error:
                window._open_error(error.key)

    def confirm_overwrite(self, name: str, *, encrypted: bool = False) -> bool:
        """Confirm replacement and disclose when encryption is removed."""
        message = tr("save.overwrite", name=name) + "\n\n" + tr("whiteout.description")
        if encrypted:
            message += "\n\n" + tr("save.unencrypted")
        return self.confirm(message)

    def confirm(self, message: str) -> bool:
        """Ask the user to confirm the supplied save message."""
        return (
            QMessageBox.question(
                self.window,
                tr("save.title"),
                message,
                Button.Yes | Button.No,
                Button.No,
            )
            == Button.Yes
        )

    def write(self, target: Path, *, overwrite: bool, flatten: bool = False) -> bool:
        """Bake and save the edits, then reopen the saved PDF."""
        window = self.window
        document = cast(PdfDocument, window.document)
        if document.forms.signed_count() and not self.confirm(
            tr("form.sig_flatten_warning" if flatten else "form.sig_warning")
        ):
            return False
        try:
            model = window.pages.editing_overlay.model
            items = tuple(model.items())
            try:
                data = bake(document, items, images=model.images, flatten=flatten)
            except WhiteoutFallback as fallback:
                pages = ", ".join(str(index + 1) for index in sorted(fallback.pages))
                if not self.confirm(tr("save.whiteout_fallback", pages=pages)):
                    return False
                data = bake(
                    document,
                    items,
                    raster_pages=frozenset(fallback.pages),
                    images=model.images,
                    flatten=flatten,
                )
            save_pdf(
                data,
                target,
                source=document.path or document.converted_from,
                expected_pages=document.page_count,
                overwrite=overwrite,
                decrypted=document.was_encrypted,
            )
        except SaveError as error:
            if error.key == "save.same_file":
                raise
            window._open_error(error.key)
            return False
        return self._after_save(target)

    def _after_save(self, target: Path) -> bool:
        window = self.window
        try:
            saved = PdfDocument.open(target)
        except PdfOpenError:
            self._saved_warning("save.reload_failed")
            return False
        except _POST_SAVE_ERRORS as error:
            self._warn_after_save(error)
            return False
        try:
            window.set_document(saved, index=window.pages.current_page)
        except _POST_SAVE_ERRORS as error:
            if window.document is not saved:
                try:
                    saved.close()
                except _POST_SAVE_ERRORS as close_error:
                    log.warning(
                        "Post-save document cleanup failed (%s)",
                        type(close_error).__name__,
                    )
            self._warn_after_save(error)
            return False
        try:
            window.settings.add_recent(cast(Path, saved.path))
            window.save_settings(raise_on_error=True)
            window._refresh_recent()
            window.statusBar().showMessage(tr("save.done"), 5000)
        except _POST_SAVE_ERRORS as error:
            self._warn_after_save(error)
        return True

    def _warn_after_save(self, error: Exception) -> None:
        log.warning("Post-save step failed (%s)", type(error).__name__)
        self._saved_warning("save.after_error")

    def _saved_warning(self, key: str) -> None:
        box = QMessageBox(
            QMessageBox.Icon.Warning,
            tr("save.saved_title"),
            tr(key),
            parent=self.window,
        )
        box.addButton(tr("close"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        box.deleteLater()

    def confirm_discard(self) -> bool:
        """Confirm that unsaved edits may be discarded."""
        window = self.window
        if not window.editing.finish_edits():
            return False
        if window.undo_stack.isClean():
            return True
        choice = QMessageBox.question(
            window,
            tr("save.title"),
            tr("save.unsaved"),
            Button.Save | Button.Discard | Button.Cancel,
            Button.Save,
        )
        return choice == Button.Discard or (choice == Button.Save and self.save())

    def refresh(self) -> None:
        """Update save action availability for the current document."""
        window = self.window
        document = window.document
        window.actions["save.as"].setEnabled(document is not None)
        window.actions["save"].setEnabled(
            document is not None
            and (document.path is None or not window.undo_stack.isClean())
        )
