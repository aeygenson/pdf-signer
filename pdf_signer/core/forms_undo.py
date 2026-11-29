"""Integrate changes to live form fields with the document's undo stack."""

from collections.abc import Callable, Sequence

from PySide6.QtGui import QUndoCommand

from pdf_signer.i18n import tr

from .forms import FormDocument
from .forms_model import FieldChange, FormError


class ChangeFields(QUndoCommand):
    """Replay a validated edit and refresh the pages it affected."""

    def __init__(
        self,
        forms: FormDocument,
        changes: Sequence[FieldChange],
        refresh: Callable[[set[int]], None],
        report: Callable[[str], None],
    ) -> None:
        """Store the forward and inverse values and radio widget identities."""
        super().__init__(tr("form.edit"))
        self.forms = forms
        self.changes = tuple(changes)
        self.inverse = tuple(
            FieldChange(
                change.field_xref,
                change.new,
                change.old,
                change.new_widget,
                change.old_widget,
            )
            for change in reversed(self.changes)
        )
        self.refresh = refresh
        self.report = report

    def _apply(self, changes: Sequence[FieldChange], *, restoring: bool) -> None:
        apply = self.forms.restore if restoring else self.forms.apply
        try:
            pages = apply(changes)
        except FormError as error:
            self.setObsolete(True)
            self.report(error.key)
        else:
            self.refresh(pages)

    def redo(self) -> None:
        """Apply the new values."""
        self._apply(self.changes, restoring=False)

    def undo(self) -> None:
        """Restore the previous values."""
        self._apply(self.inverse, restoring=True)
