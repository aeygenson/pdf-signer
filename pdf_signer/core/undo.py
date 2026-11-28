"""Provide undo commands for overlay edits."""

from collections.abc import Iterable

from PySide6.QtGui import QUndoCommand

from pdf_signer.i18n import tr

from .overlay import OverlayItem, OverlayModel


class AddItem(QUndoCommand):
    """Add one overlay item."""

    def __init__(self, model: OverlayModel, item: OverlayItem) -> None:
        """Capture the item to add and its model."""
        super().__init__(tr("item.add"))
        self.model = model
        self.item = item
        self.applied = False

    def redo(self) -> None:
        """Add the item if it is absent."""
        if not self.applied:
            self.model.add(self.item)
            self.applied = True

    def undo(self) -> None:
        """Remove the added item."""
        if self.applied:
            self.model.remove(self.item.id)
            self.applied = False


class RemoveItems(QUndoCommand):
    """Remove a group of overlay items."""

    def __init__(self, model: OverlayModel, ids: Iterable[int]) -> None:
        """Capture the items to remove, deduplicating their IDs."""
        super().__init__(tr("item.remove"))
        self.model = model
        self.items = [model.get(item_id) for item_id in dict.fromkeys(ids)]
        self.applied = False
        self.setObsolete(not self.items)

    def redo(self) -> None:
        """Remove the captured items."""
        if not self.applied:
            for item in self.items:
                self.model.remove(item.id)
            self.applied = True

    def undo(self) -> None:
        """Restore the captured items."""
        if self.applied:
            for item in self.items:
                self.model.add(item)
            self.applied = False


class ChangeItem(QUndoCommand):
    """Replace an item with an updated version."""

    def __init__(self, model: OverlayModel, old: OverlayItem, new: OverlayItem) -> None:
        """Capture both versions of the item."""
        super().__init__(tr("item.change"))
        self.model = model
        self.old = old
        self.new = new
        self.setObsolete(old == new)

    def redo(self) -> None:
        """Apply the updated item."""
        self.model.replace(self.new)

    def undo(self) -> None:
        """Restore the original item."""
        self.model.replace(self.old)
