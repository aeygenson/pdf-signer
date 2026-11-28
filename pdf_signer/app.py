import sys
from pathlib import Path

from PySide6.QtCore import QLocale, QTimer
from PySide6.QtWidgets import QApplication

from .i18n import set_language
from .settings import Settings
from .themes import apply_theme
from .ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv[:1])
    app.setApplicationName("pdf-signer")
    app.setDesktopFileName("pdf-signer")
    settings = Settings.load()
    first_run = settings.language is None
    if first_run:
        settings.language = "ru" if QLocale.system().language() == QLocale.Language.Russian else "en"
    set_language(settings.language)
    apply_theme(app, settings.theme)
    window = MainWindow(settings)
    window.show()
    if first_run:
        window.save_settings()
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        QTimer.singleShot(0, lambda: window.open_pdf(path))
    return app.exec()
