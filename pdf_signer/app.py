"""Start the Qt application and open the requested document."""

import sys
from pathlib import Path

from PySide6.QtCore import QLocale, Qt, QTimer
from PySide6.QtWidgets import QApplication

from .i18n import set_language
from .settings import Settings
from .themes import apply_theme
from .ui.main_window import MainWindow


def main() -> int:
    """Initialize the desktop app and return the Qt event loop exit code."""
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontShowIconsInMenus, on=False)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("pdf-signer")
    app.setDesktopFileName("pdf-signer")
    settings = Settings.load()
    language = settings.language
    first_run = language is None
    if language is None:
        language = (
            "ru" if QLocale.system().language() == QLocale.Language.Russian else "en"
        )
        settings.language = language
    set_language(language)
    apply_theme(app, settings.theme)
    window = MainWindow(settings)
    window.show()
    if first_run:
        window.save_settings()
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        QTimer.singleShot(0, lambda: window.open_pdf(path))
    return app.exec()
