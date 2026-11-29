"""Highlight form fields and dispatch in-page editing commands."""

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPalette, QPen
from PySide6.QtWidgets import QGraphicsRectItem

from pdf_signer.core.forms_model import FieldChange, FieldKind, FormField
from pdf_signer.core.forms_undo import ChangeFields
from pdf_signer.i18n import tr

from .form_editors import FormEditor
from .page_view import FORM_LAYER

if TYPE_CHECKING:
    from .main_window import MainWindow
    from .page_item import PageItem


_BUTTONS = (FieldKind.CHECKBOX, FieldKind.RADIO)


class FormHighlight(QGraphicsRectItem):
    """Tint one field in page display coordinates."""

    def __init__(self, field: FormField, page: PageItem, rect: QRectF) -> None:
        """Create a passive highlight below overlay items."""
        super().__init__(rect, page)
        self.field = field
        self.setZValue(FORM_LAYER)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        if field.editable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.setToolTip(
                tr(
                    "form.signature"
                    if field.kind == FieldKind.SIGNATURE
                    else "form.readonly"
                )
            )

    def style(self, palette: QPalette, *, selected: bool) -> None:
        """Apply theme colors and accent the current stop."""
        color = (
            palette.color(QPalette.ColorRole.Highlight)
            if self.field.editable
            else QColor("#808080")
        )
        color.setAlpha(45)
        self.setBrush(color)
        color.setAlpha(220 if selected else 120)
        pen = QPen(color, 2 if selected else 1)
        pen.setCosmetic(True)
        self.setPen(pen)


class FormInteraction:
    """Keep the current field and its draft local to the page view."""

    def __init__(self, window: MainWindow, finish_overlay: Callable[[], bool]) -> None:
        """Bind the controller to the editor and document view."""
        self.window = window
        self.view = window.pages
        self.finish_overlay = finish_overlay
        self.current: FormField | None = None
        self.editor: FormEditor | None = None
        self.highlights: dict[int, list[FormHighlight]] = {}

    def rebuild(self) -> None:
        """Reset scene-owned references after a page-layout rebuild."""
        self.editor = None
        self.current = None
        self.highlights.clear()
        self.refresh()

    def refresh(self) -> None:
        """Populate visible and adjacent page highlights on demand."""
        document = self.view.document
        if not document or not document.forms.has_fields():
            return
        for index in self.view.nearby_pages():
            if index not in self.highlights:
                self._add_page(index)

    def _add_page(self, index: int) -> None:
        document = self.view.document
        if document is None:
            return
        page = self.view.pages[index]
        fields = document.forms.fields(document.source_index(index))
        self.highlights[index] = [
            FormHighlight(field, page, self._rect(index, field)) for field in fields
        ]
        for mark in self.highlights[index]:
            self._style(mark)

    def _rect(self, index: int, field: FormField) -> QRectF:
        document = self.view.document
        if document is None:
            return QRectF()
        left, top, right, bottom = document.geometry(index).rect_to_display(field.rect)
        return QRectF(left, top, right - left, bottom - top)

    def restyle(self) -> None:
        """Refresh the palette, navigation accent, and highlight visibility."""
        for marks in self.highlights.values():
            for mark in marks:
                self._style(mark)

    def _style(self, mark: FormHighlight) -> None:
        selected = self.current is not None and mark.field.xref == self.current.xref
        mark.style(self.view.palette(), selected=selected)
        mark.setVisible(self.window.settings.form_highlight)

    def press(self, event: QMouseEvent) -> bool:
        """Edit a hit field after overlay input has had priority."""
        if event.button() != Qt.MouseButton.LeftButton:
            return False
        point = self.view.mapToScene(event.position().toPoint())
        if self.editor and self.editor.sceneBoundingRect().contains(point):
            return False
        if not self.finish():
            return True
        field = self._at(point)
        if field is None:
            self.current = None
            self.restyle()
            return False
        self._select(field)
        if field.editable and field.kind in _BUTTONS:
            self._toggle(field)
        return True

    def _at(self, point: QPointF) -> FormField | None:
        self.refresh()
        return next(
            (
                mark.field
                for index in self.view.nearby_pages()
                for mark in self.highlights.get(index, [])
                if mark.rect().contains(mark.mapFromScene(point))
            ),
            None,
        )

    def key(self, event: QKeyEvent) -> bool:
        """Toggle the current button with Space or move to a tab stop."""
        key = event.key()
        if key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            backward = key == Qt.Key.Key_Backtab or bool(
                event.modifiers() & Qt.KeyboardModifier.ShiftModifier
            )
            return self.step(-1 if backward else 1)
        if (
            key == Qt.Key.Key_Space
            and not self.editor
            and self.current
            and self.current.kind in _BUTTONS
            and self.current.editable
        ):
            return self._toggle(self.current)
        return False

    def step(self, step: int) -> bool:
        """Commit a draft and focus the next or previous editable field."""
        document = self.view.document
        if not document or not document.forms.has_fields():
            return False
        if not self.finish_overlay() or not self.finish():
            return True
        field = document.forms.next_field(document.order, self.current, step)
        if field is None:
            self.report("form.none")
            return True
        self._select(field, scroll=True)
        return True

    def _select(self, field: FormField, *, scroll: bool = False) -> None:
        self.current = field
        document = self.view.document
        if document is None or (index := document.display_index(field.page)) is None:
            return
        page = self.view.pages[index]
        rect = self._rect(index, field)
        if scroll:
            self.view.ensureVisible(page.mapRectToScene(rect))
        self.view.setFocus()
        self.refresh()
        self.restyle()
        if field.editable and field.kind not in _BUTTONS:
            self.editor = FormEditor(field, page, rect, self.finish, self.step)
            self.editor.setZValue(FORM_LAYER + 1)

    def _toggle(self, field: FormField) -> bool:
        document = self.view.document
        if document is None:
            return False
        if field.kind == FieldKind.CHECKBOX:
            return self._push(
                FieldChange(
                    field.field_xref,
                    field.value,
                    "" if field.selected else field.on_state,
                )
            )
        if field.selected and field.no_toggle_off:
            return True
        previous = document.forms.selected_radio(field)
        return self._push(
            FieldChange(
                field.field_xref,
                field.value,
                "" if field.selected else field.on_state,
                previous,
                None if field.selected else field.xref,
            )
        )

    def finish(self, *, commit: bool = True) -> bool:
        """Commit a changed draft or close the editor without an edit."""
        editor = self.editor
        document = self.view.document
        if not editor or document is None:
            return True
        if commit:
            field = editor.field
            value = editor.value()
            if isinstance(value, str) and (
                field.kind == FieldKind.TEXT
                or (
                    field.combo_edit
                    and value not in {export for export, _ in field.options}
                )
            ):
                value, dropped = document.forms.clean_text(field, value)
                if dropped:
                    self.report("form.unsupported_char")
            if value != field.value and not self._push(
                FieldChange(field.field_xref, field.value, value)
            ):
                editor.setFocus()
                return False
        self.editor = None
        editor.close_editor()
        return True

    def _push(self, change: FieldChange) -> bool:
        document = self.view.document
        if document is None:
            return False
        failed = False

        def report(key: str) -> None:
            nonlocal failed
            failed = True
            self.report(key)

        self.window.undo_stack.push(
            ChangeFields(document.forms, (change,), self._changed, report)
        )
        return not failed

    def _changed(self, sources: set[int]) -> None:
        document = self.view.document
        if document is None:
            return
        current = self.current
        if current and current.page in sources:
            self.current = next(
                (
                    field
                    for field in document.forms.fields(current.page)
                    if field.xref == current.xref
                ),
                None,
            )
        for source in sources:
            index = document.display_index(source)
            if index is None:
                continue
            for mark in self.highlights.pop(index, []):
                self.view.scene().removeItem(mark)
            self.view.renders.invalidate(index)
            self.window.thumbnails.model.invalidate(index)
        self.refresh()

    def report(self, key: str) -> None:
        """Show a translated form message without exposing document values."""
        self.window.statusBar().showMessage(tr(key), 5000)
