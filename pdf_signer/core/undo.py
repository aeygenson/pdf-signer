from collections.abc import Iterable

from PySide6.QtGui import QUndoCommand

from ..i18n import tr
from .overlay import OverlayItem, OverlayModel


class AddItem(QUndoCommand):
    def __init__(self, model: OverlayModel, item: OverlayItem) -> None:
        super().__init__(tr("item.add"))
        self.model = model
        self.item = item
        self.applied = False

    def redo(self) -> None:
        if not self.applied:
            self.model.add(self.item)
            self.applied = True

    def undo(self) -> None:
        if self.applied:
            self.model.remove(self.item.id)
            self.applied = False


class RemoveItems(QUndoCommand):
    def __init__(self, model: OverlayModel, ids: Iterable[int]) -> None:
        super().__init__(tr("item.remove"))
        self.model = model
        self.items = [model.get(item_id) for item_id in dict.fromkeys(ids)]
        self.applied = False
        self.setObsolete(not self.items)

    def redo(self) -> None:
        if not self.applied:
            for item in self.items:
                self.model.remove(item.id)
            self.applied = True

    def undo(self) -> None:
        if self.applied:
            for item in self.items:
                self.model.add(item)
            self.applied = False


class ChangeItem(QUndoCommand):
    def __init__(self, model: OverlayModel, old: OverlayItem, new: OverlayItem) -> None:
        super().__init__(tr("item.change"))
        self.model = model
        self.old = old
        self.new = new
        self.setObsolete(old == new)

    def redo(self) -> None:
        self.model.replace(self.new)

    def undo(self) -> None:
        self.model.replace(self.old)
