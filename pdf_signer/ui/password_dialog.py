from pathlib import Path

from PySide6.QtWidgets import QInputDialog, QLineEdit, QWidget

from ..core.document import PdfDocument, PdfPasswordError
from ..i18n import tr


def ask_password(parent: QWidget, wrong: bool) -> str | None:
    label = tr("password.wrong") if wrong else tr("password.prompt")
    password, accepted = QInputDialog.getText(parent, tr("password.title"), label,
                                              QLineEdit.EchoMode.Password)
    return password if accepted else None


def open_with_password(parent: QWidget, path: Path) -> PdfDocument | None:
    password = None
    while True:
        try:
            return PdfDocument.open(path, password)
        except PdfPasswordError as error:
            password = ask_password(parent, error.wrong)
            if password is None:
                return None
