"""Ask the user which editable format to export."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from pdf_signer.core.export.model import ExportFormat
from pdf_signer.i18n import tr


class ExportDialog(QDialog):
    """Offer Word, Excel, Writer, and Calc output formats."""

    def __init__(self, parent: QWidget) -> None:
        """Build the format choices and explain the limits of conversion."""
        super().__init__(parent)
        self.setWindowTitle(tr("export.title"))
        layout = QVBoxLayout(self)
        self._formats = tuple(ExportFormat)
        self._choices = QButtonGroup(self)
        for index, fmt in enumerate(self._formats):
            radio = QRadioButton(tr(f"export.format.{fmt}"), self)
            self._choices.addButton(radio, index)
            radio.setChecked(fmt is ExportFormat.DOCX)
            layout.addWidget(radio)
        for note in (tr("export.note"), tr("export.whiteout_warning")):
            label = QLabel(note, self)
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            layout.addWidget(label)
        buttons = QDialogButtonBox(self)
        buttons.addButton(tr("export.cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        action = buttons.addButton(
            tr("export.action"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        action.setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setMinimumWidth(440)

    def selected_format(self) -> ExportFormat:
        """Return the selected filename suffix."""
        index = self._choices.checkedId()
        return self._formats[index] if index >= 0 else ExportFormat.DOCX
