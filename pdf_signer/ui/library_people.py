from PySide6.QtWidgets import QInputDialog, QMessageBox

from ..i18n import tr
from ..library.store import Library


def request_name(parent, title: str, current: str = "") -> str | None:
    dialog = QInputDialog(parent)
    dialog.setWindowTitle(tr(title))
    dialog.setLabelText(tr("library.name"))
    dialog.setTextValue(current)
    dialog.setOkButtonText(tr("library.ok"))
    dialog.setCancelButtonText(tr("library.cancel"))
    return dialog.textValue() if dialog.exec() else None


def confirm_delete(parent, message: str) -> bool:
    dialog = QMessageBox(QMessageBox.Icon.Question, tr("library.manage"), message, parent=parent)
    yes = dialog.addButton(tr("library.delete"), QMessageBox.ButtonRole.AcceptRole)
    no = dialog.addButton(tr("library.cancel"), QMessageBox.ButtonRole.RejectRole)
    dialog.setDefaultButton(no)
    dialog.exec()
    return dialog.clickedButton() == yes


class LibraryPeople:
    def __init__(self, dialog, library: Library) -> None:
        self.dialog, self.library = dialog, library

    def add(self) -> None:
        name = request_name(self.dialog, "library.person_add")
        if name is not None:
            person = self.library.add_person(name)
            self.dialog.select_person(person.id)

    def rename(self) -> None:
        selected = self.dialog.person_id()
        person = next((entry for entry in self.library.people() if entry.id == selected), None)
        if person:
            name = request_name(self.dialog, "library.rename", self.library.person_name(person))
            if name is not None:
                self.library.rename_person(selected, name)

    def delete(self) -> None:
        selected = self.dialog.person_id()
        if selected and confirm_delete(self.dialog, tr("library.delete_person", n=len(self.library.items(selected)))):
            self.library.delete_person(selected)

    def move(self, delta: int) -> None:
        if selected := self.dialog.person_id():
            self.library.move_person(selected, delta)
