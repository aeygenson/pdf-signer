"""Connect library bundle operations to file pickers and messages."""

from pathlib import Path

from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox

from pdf_signer.i18n import tr
from pdf_signer.library.store import Library


class LibraryTransfer:
    """Handle export and import from the library management dialog."""

    def __init__(self, dialog: QDialog, library: Library) -> None:
        """Remember the owner dialog and the active library."""
        self.dialog = dialog
        self.library = library

    def export_(self) -> None:
        """Warn about the contents and save a bundle to the chosen path."""
        title = tr("library.manage")
        if (
            QMessageBox.question(
                self.dialog,
                title,
                tr("library.export_warning"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        path, _ = QFileDialog.getSaveFileName(
            self.dialog,
            tr("library.export"),
            "pdf-signer-library.json",
            tr("library.bundle_filter"),
        )
        if path:
            self.library.export_to(Path(path))
            QMessageBox.information(self.dialog, title, tr("library.exported"))

    def import_(self) -> None:
        """Import a selected bundle and summarize the result."""
        path, _ = QFileDialog.getOpenFileName(
            self.dialog, tr("library.import"), "", tr("library.bundle_filter")
        )
        if path:
            result = self.library.import_from(Path(path))
            key = "library.imported_people" if result.people else "library.imported"
            QMessageBox.information(
                self.dialog,
                tr("library.manage"),
                tr(key, n=result.added, m=result.skipped, p=result.people),
            )
