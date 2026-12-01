from collections.abc import Iterable

import pytest
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QLabel,
    QMenu,
    QMenuBar,
    QPushButton,
    QWidget,
    QWidgetAction,
)
from pytestqt.qtbot import QtBot

from pdf_signer.i18n import set_language, tr, translator
from pdf_signer.settings import Settings
from pdf_signer.strings import en
from pdf_signer.themes import apply_theme
from pdf_signer.ui.library_dialog import LibraryDialog
from pdf_signer.ui.main_window import MainWindow
from pdf_signer.ui.scan_dialog import ScanDialog
from pdf_signer.ui.settings_dialog import SettingsDialog
from pdf_signer.ui.typed_dialog import TypedDialog


def _visible_text(root: QWidget) -> Iterable[tuple[str, str]]:
    yield "window title", root.windowTitle()
    for action in root.findChildren(QAction):
        # Tool-button popup menus and widget actions may have no caption.
        if (
            action.isVisible()
            and not action.isSeparator()
            and not isinstance(action, QWidgetAction)
            and (
                action.text()
                or any(
                    isinstance(owner, (QMenu, QMenuBar))
                    for owner in action.associatedObjects()
                )
            )
        ):
            yield type(action).__name__, action.text()
    for button in root.findChildren(QAbstractButton):
        if button.isVisible() and (isinstance(button, QPushButton) or button.text()):
            yield type(button).__name__, button.text()
    for label in root.findChildren(QLabel):
        # Preview and status labels may be intentionally blank until populated.
        if label.isVisible() and (label.buddy() is not None or label.text()):
            yield type(label).__name__, label.text()


def test_language_and_theme_switch_in_existing_window(
    qtbot: QtBot, qapp: QApplication, caplog: pytest.LogCaptureFixture
) -> None:
    previous = translator.language
    window = MainWindow(Settings(language="en", theme="light"))
    qtbot.addWidget(window)
    window.show()
    settings = SettingsDialog(window.settings, window)
    qtbot.addWidget(settings)
    settings.changed.connect(window.apply_settings)
    settings.show()
    library = LibraryDialog(window.editing.library, window)
    qtbot.addWidget(library)
    library.show()
    person, *_ = library.library.people()
    scan = ScanDialog(library.library, person.id, library)
    qtbot.addWidget(scan)
    scan.show()
    window.apply_settings()
    light = qapp.palette().window().color()
    try:
        for language, theme in (("ru", "dark"), ("en", "light")):
            settings.language.setCurrentIndex(settings.language.findData(language))
            settings.theme.setCurrentIndex(settings.theme.findData(theme))
            assert translator.language == language
            assert window.settings.theme == theme
            assert (qapp.palette().window().color() == light) is (theme == "light")
            assert window.windowTitle() == tr("app")
            assert settings.windowTitle() == tr("settings")
            assert scan.windowTitle() == tr("scan.title")
            typed = TypedDialog(library.library, person.id, library)
            qtbot.addWidget(typed)
            typed.show()
            try:
                assert typed.windowTitle() == tr("typed.title")
                for root in (window, settings, library, scan, typed):
                    for control, label in _visible_text(root):
                        assert label.strip(), (type(root).__name__, control)
                        assert label not in en.STRINGS, (language, control, label)
            finally:
                typed.close()
    finally:
        set_language(previous)
        apply_theme(qapp, "system")
    assert not [
        record.message
        for record in caplog.records
        if record.name == "pdf_signer.i18n"
        and record.message.startswith("Missing translation:")
    ]
