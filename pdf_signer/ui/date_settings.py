from datetime import date

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QComboBox, QLabel, QLineEdit, QVBoxLayout, QWidget

from ..core.datefmt import PRESETS, format_date, validate_pattern
from ..i18n import tr
from ..settings import Settings


class DateSettings(QWidget):
    def __init__(self, settings: Settings) -> None:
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
        value = self.settings.date_format
        with QSignalBlocker(self.formats), QSignalBlocker(self.pattern):
            self.formats.clear()
            for preset in PRESETS:
                self.formats.addItem(format_date(date.today(), preset, self.settings.language), preset)
            self.formats.addItem(tr("date.custom"), "custom")
            key = "custom" if value.startswith("custom:") else value
            self.formats.setCurrentIndex(max(0, self.formats.findData(key)))
            self.pattern.setText(value.removeprefix("custom:") if key == "custom" else "")
        self.pattern.setPlaceholderText(tr("date.pattern"))
        self.pattern.setAccessibleName(tr("date.pattern"))
        self.formats.setAccessibleName(tr("date.format"))
        self.update_preview()

    def value(self) -> str | None:
        key = self.formats.currentData()
        if key == "custom":
            pattern = self.pattern.text()
            return f"custom:{pattern}" if validate_pattern(pattern) else None
        return key

    def update_preview(self) -> None:
        self.pattern.setVisible(self.formats.currentData() == "custom")
        fmt = self.value()
        self.preview.setText(tr("date.invalid") if fmt is None else tr(
            "date.preview", date=format_date(date.today(), fmt, self.settings.language)))
