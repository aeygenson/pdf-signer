"""Connect document editing, save, and signature actions to the main window."""

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject
from PySide6.QtGui import QUndoStack

from pdf_signer.core.overlay import OverlayModel
from pdf_signer.i18n import tr
from pdf_signer.library.store import Library

from .overlay_interaction import OverlayInteraction
from .page_actions import PageActions
from .save_actions import SaveActions
from .share_actions import Sharing
from .signature_menu import SignatureMenu
from .tools import Tools

if TYPE_CHECKING:
    from .main_window import MainWindow


class Editing(QObject):
    """Coordinate the undo stack and document editing tools."""

    def __init__(self, window: MainWindow) -> None:
        """Wire the editing controllers and undo actions into the window."""
        super().__init__(window)
        self.window = window
        stack = window.undo_stack = QUndoStack(self)
        self.saving = SaveActions(window)
        self.sharing = Sharing(window)
        self.tools = Tools(window)
        self.pages = PageActions(window)
        self.library = Library()
        window.pages.overlay = OverlayInteraction(
            window.pages, OverlayModel(window), stack, self.tools, self.library
        )
        self.signature_menu = SignatureMenu(
            window, self.library, window.pages.editing_overlay.signatures
        )
        for key, handler, shortcuts in (
            ("undo", lambda: self.history(stack.undo), ("Ctrl+Z",)),
            ("redo", lambda: self.history(stack.redo), ("Ctrl+Shift+Z", "Ctrl+Y")),
        ):
            action = window._action(key, handler, shortcuts)
            window.edit_menu.addAction(action)
        stack.cleanChanged.connect(self.refresh)
        stack.canUndoChanged.connect(self.refresh)
        stack.canRedoChanged.connect(self.refresh)
        stack.indexChanged.connect(self.sync_selection)

    def sync_selection(self) -> None:
        """Refresh the tools for the current overlay selection."""
        self.tools.sync_selection()

    def history(self, action: Callable[[], None]) -> None:
        """Finish the current text edit before applying an undo or redo."""
        if self.window.pages.editing_overlay.finish_text(commit=True):
            action()

    def clear(self) -> None:
        """Discard drafts, overlays, and undo history for the current document."""
        self.window.pages.editing_overlay.finish_text(commit=False)
        self.window.pages.editing_overlay.model.clear()
        self.window.pages.editing_overlay.images.decoded.clear()
        self.tools.clear_tool()
        self.window.undo_stack.clear()
        self.window.undo_stack.setClean()

    def refresh(self) -> None:
        """Update the title, history actions, and save availability."""
        window = self.window
        stack = window.undo_stack
        title = tr("app")
        if window.document:
            path = window.document.path
            name = path.name if path is not None else tr("untitled")
            title = (
                tr("title", name=name)
                if stack.isClean()
                else tr("title_modified", name=name)
            )
        window.setWindowTitle(title)
        window.actions["undo"].setEnabled(stack.canUndo())
        window.actions["redo"].setEnabled(stack.canRedo())
        self.saving.refresh()
        self.sharing.refresh()

    def retranslate(self) -> None:
        """Refresh translated editing commands."""
        self.pages.retranslate()
        self.tools.retranslate()
        self.signature_menu.retranslate()
        self.refresh()
