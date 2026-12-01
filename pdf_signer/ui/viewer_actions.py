"""Register the main viewer's Qt actions and keyboard shortcuts."""

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QFileDialog, QSizePolicy, QToolBar, QWidget

from pdf_signer.core.convert import is_convertible
from pdf_signer.i18n import tr

if TYPE_CHECKING:
    from .main_window import MainWindow


def register_viewer_actions(window: MainWindow) -> None:
    """Install document, navigation, and settings actions in the window registry."""
    window._action("open", lambda: choose_pdf(window), ("Ctrl+O",))
    window._action("quit", window.close, ("Ctrl+Q",))
    window._action("zoom_in", lambda: window.pages.zoom_by(1.2), ("Ctrl++", "Ctrl+="))
    window._action("zoom_out", lambda: window.pages.zoom_by(1 / 1.2), ("Ctrl+-",))
    window._action("fit_width", lambda: window.pages.fit("fit_width"))
    window._action("fit_page", lambda: window.pages.fit("fit_page"))
    window._action(
        "thumbnails",
        lambda checked: window.toggle_thumbnails(enabled=checked),
        ("F4",),
        checked=window.settings.thumbnails_visible,
    )
    window._action("larger_thumbnails", lambda: window.resize_thumbnails(20))
    window._action("smaller_thumbnails", lambda: window.resize_thumbnails(-20))
    window._action(
        "dark_pages",
        lambda checked: window.toggle_dark_pages(enabled=checked),
        checked=window.settings.dark_pages,
    )
    window._action("find", window.search_bar.activate, ("Ctrl+F",))
    window._action("find_next", lambda: window.search_bar.move(1), ("F3",))
    window._action("find_previous", lambda: window.search_bar.move(-1), ("Shift+F3",))
    window._action("settings", window.open_settings)


def build_menus(window: MainWindow) -> None:
    """Build the main window menus in their display order."""
    window.file_menu = window.menuBar().addMenu("")
    window.file_menu.addAction(window.actions["open"])
    window.recent_menu = window.file_menu.addMenu("")
    window.file_menu.addSeparator()
    window.file_menu.addAction(window.actions["quit"])
    window.edit_menu = window.menuBar().addMenu("")
    window.view_menu = window.menuBar().addMenu("")
    for key in ("find", "find_next", "find_previous"):
        window.edit_menu.addAction(window.actions[key])
    for key in (
        "zoom_in",
        "zoom_out",
        "fit_width",
        "fit_page",
        "thumbnails",
        "larger_thumbnails",
        "smaller_thumbnails",
        "dark_pages",
    ):
        window.view_menu.addAction(window.actions[key])
    window.menuBar().addAction(window.actions["settings"])


def build_toolbar(window: MainWindow) -> None:
    """Install the toolbar and reserve positions for the editing actions."""
    window.toolbar = QToolBar(window)
    window.toolbar.setMovable(False)
    window.addToolBar(window.toolbar)
    window.toolbar.addAction(window.actions["open"])
    window.file_slot = window.toolbar.addSeparator()
    window.toolbar.addAction(window.actions["zoom_out"])
    window.toolbar.addWidget(window.zoom_status)
    for key in ("zoom_in", "fit_width", "fit_page", "thumbnails"):
        window.toolbar.addAction(window.actions[key])
    spacer = QWidget()
    spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    window.tool_slot = window.toolbar.addWidget(spacer)
    window.toolbar.addAction(window.actions["settings"])


def choose_pdf(window: MainWindow) -> None:
    """Prompt for a PDF or convertible document and open the selected path."""
    dialog = QFileDialog(window, tr("open").replace("&", ""), "", tr("open_filter"))
    dialog.setOption(QFileDialog.Option.DontUseNativeDialog)
    dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
    if dialog.exec():
        files = dialog.selectedFiles()
        if files:
            window.open_pdf(Path(files[0]))
    dialog.deleteLater()


def open_dropped_pdf(window: MainWindow, event: QDropEvent) -> None:
    """Open the first supported document in a drop."""
    for url in event.mimeData().urls():
        if url.isLocalFile():
            path = Path(url.toLocalFile())
            if path.suffix.lower() == ".pdf" or is_convertible(path):
                if window.open_pdf(path):
                    event.acceptProposedAction()
                return
    window._open_error("error.invalid")
