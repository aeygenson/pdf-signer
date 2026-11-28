"""Prompt for names and dispatch library person operations."""

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QInputDialog, QMessageBox, QWidget

from pdf_signer.i18n import tr
from pdf_signer.library.store import Library

if TYPE_CHECKING:
    from .library_dialog import LibraryDialog


def request_name(parent: QWidget, title: str, current: str = "") -> str | None:
    """Prompt for a name and return None when cancelled."""
    dialog = QInputDialog(parent)
    dialog.setWindowTitle(tr(title))
    dialog.setLabelText(tr("library.name"))
    dialog.setTextValue(current)
    dialog.setOkButtonText(tr("library.ok"))
    dialog.setCancelButtonText(tr("library.cancel"))
    return dialog.textValue() if dialog.exec() else None


def confirm_delete(parent: QWidget, message: str) -> bool:
    """Ask for confirmation before deleting a library record."""
    dialog = QMessageBox(
        QMessageBox.Icon.Question, tr("library.manage"), message, parent=parent
    )
    yes = dialog.addButton(tr("library.delete"), QMessageBox.ButtonRole.AcceptRole)
    no = dialog.addButton(tr("library.cancel"), QMessageBox.ButtonRole.RejectRole)
    dialog.setDefaultButton(no)
    dialog.exec()
    return dialog.clickedButton() == yes


class LibraryPeople:
    """Handle person changes from the library dialog."""

    def __init__(self, dialog: LibraryDialog, library: Library) -> None:
        """Connect person operations to the dialog and backing library."""
        self.dialog, self.library = dialog, library

    def add(self) -> None:
        """Prompt for a new person and select the added record."""
        name = request_name(self.dialog, "library.person_add")
        if name is not None:
            person = self.library.add_person(name)
            self.dialog.select_person(person.id)

    def rename(self) -> None:
        """Prompt for a new name for the selected person."""
        selected = self.dialog.person_id()
        if selected is None:
            return
        person = next(
            (entry for entry in self.library.people() if entry.id == selected), None
        )
        if person:
            name = request_name(
                self.dialog, "library.rename", self.library.person_name(person)
            )
            if name is not None:
                self.library.rename_person(selected, name)

    def delete(self) -> None:
        """Delete the selected person after confirmation."""
        selected = self.dialog.person_id()
        if selected and confirm_delete(
            self.dialog,
            tr("library.delete_person", n=len(self.library.items(selected))),
        ):
            self.library.delete_person(selected)

    def move(self, delta: int) -> None:
        """Reorder the selected person by the requested offset."""
        if selected := self.dialog.person_id():
            self.library.move_person(selected, delta)
