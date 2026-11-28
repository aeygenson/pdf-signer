from collections.abc import Callable, Iterable

from PySide6.QtGui import QUndoCommand

from ..i18n import tr
from .document import PdfDocument


class _PageCommand(QUndoCommand):
    def __init__(self, label: str, reload: Callable[[], None], failed: Callable[[], None]) -> None:
        super().__init__(label)
        self.reload = reload
        self.failed = failed

    def apply(self, change: Callable[[], None]) -> None:
        try:
            change()
        except RuntimeError:
            self.setObsolete(True)
            self.failed()
        else:
            self.reload()


class RotatePages(_PageCommand):
    def __init__(self, document: PdfDocument, source_pages: Iterable[int], delta: int,
                 reload: Callable[[], None], failed: Callable[[], None]) -> None:
        super().__init__(tr("page.left") if delta == -90 else tr("page.right"), reload, failed)
        self.document = document
        targets = set(source_pages)
        self.before = {source: document.rotation(index) for index, source in enumerate(document.order)
                       if source in targets}
        self.after = {source: (angle + delta) % 360 for source, angle in self.before.items()}
        self.setObsolete(not self.before)

    def redo(self) -> None:
        self.apply(lambda: self.document.set_rotations(self.after))

    def undo(self) -> None:
        self.apply(lambda: self.document.set_rotations(self.before))


class DeletePages(_PageCommand):
    def __init__(self, document: PdfDocument, source_pages: Iterable[int],
                 reload: Callable[[], None], failed: Callable[[], None]) -> None:
        super().__init__(tr("page.delete"), reload, failed)
        self.document = document
        targets = set(source_pages)
        self.before = document.order
        self.after = tuple(source for source in self.before if source not in targets)
        if not self.after:
            raise ValueError("At least one page must remain")
        self.setObsolete(self.before == self.after)

    def redo(self) -> None:
        self.apply(lambda: self.document.set_order(self.after))

    def undo(self) -> None:
        self.apply(lambda: self.document.set_order(self.before))
