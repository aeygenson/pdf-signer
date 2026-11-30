"""Start the Qt application and open the requested document."""

import sys
from pathlib import Path

from PySide6.QtCore import QLocale, Qt, QTimer
from PySide6.QtWidgets import QApplication

from .i18n import set_language
from .settings import Settings
from .themes import apply_theme
from .ui.main_window import MainWindow
from .ui.open_events import FileOpenFilter


def create_window(app: QApplication, settings: Settings) -> MainWindow:
    """Apply language and theme, build and show the main window."""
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
    return window


def first_file_argument(argv: list[str]) -> Path | None:
    """Return the first argument that does not start with a dash."""
    return next((Path(item) for item in argv[1:] if not item.startswith("-")), None)


def main() -> int:
    """Initialize the desktop app and return the Qt event loop exit code."""
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontShowIconsInMenus, on=False)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("pdf-signer")
    app.setDesktopFileName("pdf-signer")
    settings = Settings.load()
    open_filter = FileOpenFilter(app)
    app.installEventFilter(open_filter)
    window = create_window(app, settings)
    open_filter.attach(window)
    path = first_file_argument(sys.argv)
    if path is not None:
        QTimer.singleShot(0, lambda: window.open_pdf(path))
    return app.exec()
