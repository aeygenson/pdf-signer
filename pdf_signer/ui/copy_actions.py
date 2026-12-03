"""Register the page copy actions and build the page context menu."""

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QMenu

if TYPE_CHECKING:
    from .main_window import MainWindow
    from .text_selection import TextSelection


class CopyActions:
    """Share copy actions across the menu bar and page context menu."""

    def __init__(self, window: MainWindow, selection: TextSelection) -> None:
        """Register the native Copy shortcut and populate the Edit menu."""
        self.selection = selection
        self.copy_action = window._action("copy", selection.copy)
        window.edit_menu.addSeparator()
        window.edit_menu.addAction(self.copy_action)
        window.edit_menu.addAction(window.actions["tool.area"])
        self.retranslate()

    def retranslate(self) -> None:
        """Synchronize Copy availability after the window updates action labels."""
        self.copy_action.setEnabled(self.selection.has_selection())


def build_context_menu(window: MainWindow) -> QMenu:
    """Build the page menu using the shared actions."""
    menu = QMenu(window.pages)
    menu.addAction(window.actions["copy"])
    menu.addAction(window.actions["tool.area"])
    return menu
