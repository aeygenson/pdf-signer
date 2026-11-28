from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject
from PySide6.QtGui import QUndoStack

from ..core.overlay import OverlayModel
from ..i18n import tr
from ..library.store import Library
from .overlay_interaction import OverlayInteraction
from .page_actions import PageActions
from .save_actions import SaveActions
from .signature_menu import SignatureMenu
from .tools import Tools

if TYPE_CHECKING:
    from .main_window import MainWindow


class Editing(QObject):
    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window)
        self.window = window
        stack = window.undo_stack = QUndoStack(self)
        self.saving = SaveActions(window)
        self.tools = Tools(window)
        self.pages = PageActions(window)
        self.library = Library()
        window.pages.overlay = OverlayInteraction(window.pages, OverlayModel(window), stack, self.tools, self.library)
        self.signature_menu = SignatureMenu(window, self.library, window.pages.overlay.signatures)
        for key, handler, shortcuts in (("undo", lambda: self.history(stack.undo), ("Ctrl+Z",)),
                                        ("redo", lambda: self.history(stack.redo), ("Ctrl+Shift+Z", "Ctrl+Y"))):
            action = window._action(key, handler, shortcuts)
            window.edit_menu.addAction(action)
        stack.cleanChanged.connect(self.refresh)
        stack.canUndoChanged.connect(self.refresh)
        stack.canRedoChanged.connect(self.refresh)
        stack.indexChanged.connect(self.sync_selection)

    def sync_selection(self) -> None:
        self.tools.sync_selection()

    def history(self, action: Callable[[], None]) -> None:
        if self.window.pages.overlay.finish_text(True):
            action()

    def clear(self) -> None:
        self.window.pages.overlay.finish_text(False)
        self.window.pages.overlay.model.clear()
        self.window.pages.overlay.images.decoded.clear()
        self.tools.clear_tool()
        self.window.undo_stack.clear()
        self.window.undo_stack.setClean()

    def refresh(self) -> None:
        window = self.window
        stack = window.undo_stack
        title = tr("app")
        if window.document:
            path = window.document.path
            name = path.name if path is not None else tr("untitled")
            title = tr("title", name=name) if stack.isClean() else tr("title_modified", name=name)
        window.setWindowTitle(title)
        window.actions["undo"].setEnabled(stack.canUndo())
        window.actions["redo"].setEnabled(stack.canRedo())
        self.saving.refresh()

    def retranslate(self) -> None:
        self.pages.retranslate()
        self.tools.retranslate()
        self.signature_menu.retranslate()
        self.refresh()
