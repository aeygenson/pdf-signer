from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QLabel, QPushButton, QWidget,
)

from ..i18n import tr, translator
from ..settings import Settings


class SettingsDialog(QDialog):
    changed = Signal()

    def __init__(self, settings: Settings, parent: QWidget) -> None:
        super().__init__(parent)
        self.settings = settings
        self.language_label = QLabel()
        self.theme_label = QLabel()
        self.language = QComboBox()
        self.theme = QComboBox()
        self.dark_pages = QCheckBox()
        self.dismiss = QPushButton()
        layout = QFormLayout(self)
        layout.addRow(self.language_label, self.language)
        layout.addRow(self.theme_label, self.theme)
        layout.addRow(self.dark_pages)
        layout.addRow(self.dismiss)
        self.language_label.setBuddy(self.language)
        self.theme_label.setBuddy(self.theme)
        self.language.currentIndexChanged.connect(self.update_settings)
        self.theme.currentIndexChanged.connect(self.update_settings)
        self.dark_pages.toggled.connect(self.update_settings)
        self.dismiss.clicked.connect(self.accept)
        translator.changed.connect(self.retranslate)
        self.retranslate()

    def retranslate(self) -> None:
        self.setWindowTitle(tr("settings"))
        self.language_label.setText(tr("language"))
        self.theme_label.setText(tr("theme"))
        self.dismiss.setText(tr("close"))
        self.dark_pages.setText(tr("dark_pages"))
        self.dark_pages.blockSignals(True)
        self.dark_pages.setChecked(self.settings.dark_pages)
        self.dark_pages.blockSignals(False)
        for combo, selected, items in (
            (self.language, self.settings.language, (("en", tr("language_en")), ("ru", tr("language_ru")))),
            (self.theme, self.settings.theme, (("system", tr("theme_system")),
                                              ("light", tr("theme_light")), ("dark", tr("theme_dark")))),
        ):
            combo.blockSignals(True)
            combo.clear()
            for value, label in items:
                combo.addItem(label, value)
            combo.setCurrentIndex(max(0, combo.findData(selected)))
            combo.blockSignals(False)

    def update_settings(self) -> None:
        self.settings.language = self.language.currentData()
        self.settings.theme = self.theme.currentData()
        self.settings.dark_pages = self.dark_pages.isChecked()
        self.changed.emit()
