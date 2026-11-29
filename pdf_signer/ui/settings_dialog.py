"""Present application preferences and apply edits."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from pdf_signer.i18n import tr, translator
from pdf_signer.settings import Settings

from .date_settings import DateSettings


class SettingsDialog(QDialog):
    """Expose language, appearance, and date preferences."""

    changed = Signal()

    def __init__(self, settings: Settings, parent: QWidget) -> None:
        """Build the preferences controls and connect change signals."""
        super().__init__(parent)
        self.settings = settings
        self.language_label = QLabel()
        self.theme_label = QLabel()
        self.toolbar_style_label = QLabel()
        self.language = QComboBox()
        self.theme = QComboBox()
        self.toolbar_style = QComboBox()
        self.dark_pages = QCheckBox()
        self.date_label = QLabel()
        self.date_settings = DateSettings(settings)
        self.dismiss = QPushButton()
        layout = QFormLayout(self)
        layout.addRow(self.language_label, self.language)
        layout.addRow(self.theme_label, self.theme)
        layout.addRow(self.toolbar_style_label, self.toolbar_style)
        layout.addRow(self.dark_pages)
        layout.addRow(self.date_label, self.date_settings)
        layout.addRow(self.dismiss)
        self.language_label.setBuddy(self.language)
        self.theme_label.setBuddy(self.theme)
        self.toolbar_style_label.setBuddy(self.toolbar_style)
        self.language.currentIndexChanged.connect(self.update_settings)
        self.theme.currentIndexChanged.connect(self.update_settings)
        self.toolbar_style.currentIndexChanged.connect(self.update_settings)
        self.dark_pages.toggled.connect(self.update_settings)
        self.dismiss.clicked.connect(self.accept)
        self.date_settings.formats.currentIndexChanged.connect(self.update_date)
        self.date_settings.pattern.textChanged.connect(self.update_date)
        translator.changed.connect(self.retranslate)
        self.retranslate()

    def retranslate(self) -> None:
        """Translate the labels and populate the available settings."""
        self.setWindowTitle(tr("settings"))
        self.language_label.setText(tr("language"))
        self.theme_label.setText(tr("theme"))
        self.toolbar_style_label.setText(tr("toolbar_style"))
        self.dismiss.setText(tr("close"))
        self.dark_pages.setText(tr("dark_pages"))
        self.date_label.setText(tr("date.format"))
        self.date_settings.retranslate()
        self.dark_pages.blockSignals(True)  # noqa: FBT003  # PY-DEF-3: Qt's blockSignals argument is positional-only.
        self.dark_pages.setChecked(self.settings.dark_pages)
        self.dark_pages.blockSignals(False)  # noqa: FBT003  # PY-DEF-3: Qt's blockSignals argument is positional-only.
        for combo, selected, items in (
            (
                self.language,
                self.settings.language,
                (("en", tr("language_en")), ("ru", tr("language_ru"))),
            ),
            (
                self.theme,
                self.settings.theme,
                (
                    ("system", tr("theme_system")),
                    ("light", tr("theme_light")),
                    ("dark", tr("theme_dark")),
                ),
            ),
            (
                self.toolbar_style,
                self.settings.toolbar_style,
                (
                    ("icons", tr("toolbar_style_icons")),
                    ("icons_text", tr("toolbar_style_icons_text")),
                    ("text", tr("toolbar_style_text")),
                ),
            ),
        ):
            combo.blockSignals(True)  # noqa: FBT003  # PY-DEF-3: Qt's blockSignals argument is positional-only.
            combo.clear()
            for value, label in items:
                combo.addItem(label, value)
            combo.setCurrentIndex(max(0, combo.findData(selected)))
            combo.blockSignals(False)  # noqa: FBT003  # PY-DEF-3: Qt's blockSignals argument is positional-only.

    def update_settings(self) -> None:
        """Read selected preferences into the current settings."""
        self.settings.language = self.language.currentData()
        self.settings.theme = self.theme.currentData()
        self.settings.toolbar_style = self.toolbar_style.currentData()
        self.settings.dark_pages = self.dark_pages.isChecked()
        self.changed.emit()

    def update_date(self) -> None:
        """Apply the current date format when it is valid."""
        value = self.date_settings.value()
        if value is not None:
            self.settings.date_format = value
            self.changed.emit()
