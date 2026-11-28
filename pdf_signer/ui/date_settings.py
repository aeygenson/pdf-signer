"""Edit and preview the date format used for PDF overlays."""

from datetime import date
from typing import cast

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QComboBox, QLabel, QLineEdit, QVBoxLayout, QWidget

from pdf_signer.core.datefmt import PRESETS, format_date, validate_pattern
from pdf_signer.i18n import tr
from pdf_signer.settings import Settings


class DateSettings(QWidget):
    """Show preset and custom date format controls."""

    def __init__(self, settings: Settings) -> None:
        """Create the date format picker and preview."""
        super().__init__()
        self.settings = settings
        self.formats = QComboBox()
        self.pattern = QLineEdit()
        self.preview = QLabel()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for widget in (self.formats, self.pattern, self.preview):
            layout.addWidget(widget)
        self.formats.currentIndexChanged.connect(self.update_preview)
        self.pattern.textChanged.connect(self.update_preview)

    def retranslate(self) -> None:
        """Translate labels and rebuild presets for the current locale."""
        value = self.settings.date_format
        with QSignalBlocker(self.formats), QSignalBlocker(self.pattern):
            self.formats.clear()
            for preset in PRESETS:
                self.formats.addItem(
                    format_date(date.today(), preset, self.settings.language), preset
                )
            self.formats.addItem(tr("date.custom"), "custom")
            key = "custom" if value.startswith("custom:") else value
            self.formats.setCurrentIndex(max(0, self.formats.findData(key)))
            self.pattern.setText(
                value.removeprefix("custom:") if key == "custom" else ""
            )
        self.pattern.setPlaceholderText(tr("date.pattern"))
        self.pattern.setAccessibleName(tr("date.pattern"))
        self.formats.setAccessibleName(tr("date.format"))
        self.update_preview()

    def value(self) -> str | None:
        """Return the selected format or None for an invalid custom pattern."""
        key = self.formats.currentData()
        if key == "custom":
            pattern = self.pattern.text()
            return f"custom:{pattern}" if validate_pattern(pattern) else None
        return cast(str | None, key)

    def update_preview(self) -> None:
        """Show the current date with the selected format."""
        self.pattern.setVisible(self.formats.currentData() == "custom")
        fmt = self.value()
        self.preview.setText(
            tr("date.invalid")
            if fmt is None
            else tr(
                "date.preview",
                date=format_date(date.today(), fmt, self.settings.language),
            )
        )
