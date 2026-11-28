"""Prompt for a PDF password and retry opening when needed."""

from pathlib import Path

from PySide6.QtWidgets import QInputDialog, QLineEdit, QWidget

from pdf_signer.core.document import PdfDocument, PdfPasswordError
from pdf_signer.i18n import tr


def ask_password(parent: QWidget, wrong: bool) -> str | None:  # noqa: FBT001  # PY-DEF-3: Preserve the existing password prompt interface.
    """Return the entered password or None if the user cancels."""
    label = tr("password.wrong") if wrong else tr("password.prompt")
    password, accepted = QInputDialog.getText(
        parent, tr("password.title"), label, QLineEdit.EchoMode.Password
    )
    return password if accepted else None


def open_with_password(parent: QWidget, path: Path) -> PdfDocument | None:
    """Open the requested PDF, prompting again if a password is rejected."""
    password = None
    while True:
        try:
            return PdfDocument.open(path, password)
        except PdfPasswordError as error:
            password = ask_password(parent, error.wrong)
            if password is None:
                return None
