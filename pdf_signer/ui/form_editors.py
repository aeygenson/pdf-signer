"""Present a Qt editor within the displayed bounds of an AcroForm field."""

from collections.abc import Callable
from typing import cast

from PySide6.QtCore import QEvent, QObject, QRectF, Qt, QTimer
from PySide6.QtGui import QFocusEvent, QKeyEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QGraphicsProxyWidget,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QWidget,
)

from pdf_signer.core.forms_model import FieldKind, FieldValue, FormField

from .page_item import PageItem


class FormEditor(QGraphicsProxyWidget):
    """Own one draft until the controller commits or discards it."""

    def __init__(
        self,
        field: FormField,
        page: PageItem,
        rect: QRectF,
        finish: Callable[..., bool],
        step: Callable[[int], bool],
    ) -> None:
        """Install the editor and its key handlers in page display coordinates."""
        super().__init__(page)
        self.field = field
        self.finish = finish
        self.step = step
        self.active = True
        self.control = self._control()
        self.control.setMinimumSize(0, 0)
        self.setWidget(self.control)
        self.setMinimumSize(0, 0)
        self.setGeometry(rect)
        self.filter = EditorKeys(self)
        self.control.installEventFilter(self.filter)
        for child in self.control.findChildren(QWidget):
            child.installEventFilter(self.filter)
        self.setFocus()
        self.control.setFocus()

    def _control(self) -> QWidget:
        field = self.field
        if field.kind == FieldKind.COMBO:
            return self._combo()
        if field.kind == FieldKind.LIST:
            return self._list()
        if field.multiline:
            text = QPlainTextEdit(str(field.value))
            text.textChanged.connect(self._limit_multiline)
            return text
        line = QLineEdit(str(field.value))
        line.setMaxLength(field.max_length)
        return line

    def _limit_multiline(self) -> None:
        text = cast(QPlainTextEdit, self.control)
        value = text.toPlainText()
        if len(value) > self.field.max_length:
            cursor = text.textCursor()
            position = min(cursor.position(), self.field.max_length)
            text.setPlainText(value[: self.field.max_length])
            cursor = text.textCursor()
            cursor.setPosition(position)
            text.setTextCursor(cursor)

    def _combo(self) -> QComboBox:
        field = self.field
        combo = QComboBox()
        combo.setEditable(field.combo_edit)
        for export, label in field.options:
            combo.addItem(label, export)
        index = combo.findData(field.value)
        combo.setCurrentIndex(index)
        if line := combo.lineEdit():
            line.setMaxLength(field.max_length)
            if index == -1:
                line.setText(str(field.value))
        if not field.combo_edit:
            combo.activated.connect(self.commit_later)
        return combo

    def _list(self) -> QListWidget:
        field = self.field
        choices = QListWidget()
        if field.multi_select:
            choices.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        for index, (export, label) in enumerate(field.options):
            choices.addItem(label)
            choices.item(index).setSelected(export in field.value)
        if not field.multi_select:
            choices.itemClicked.connect(self.commit_later)
        return choices

    def value(self) -> FieldValue:
        """Read the editor's PDF value, using exports for choice items."""
        control = self.control
        if isinstance(control, QComboBox):
            index = control.currentIndex()
            if index >= 0 and control.currentText() == control.itemText(index):
                return self.field.options[index][0]
            return control.currentText()
        if isinstance(control, QListWidget):
            return tuple(
                export
                for index, (export, _) in enumerate(self.field.options)
                if control.item(index).isSelected()
            )
        if isinstance(control, QPlainTextEdit):
            return control.toPlainText()
        return cast(QLineEdit, control).text()

    def commit_later(self) -> None:
        """Commit after Qt dispatches the active control event."""
        QTimer.singleShot(0, self, self._commit)

    def _commit(self) -> None:
        if self.active:
            self.finish()

    def _commit_on_focus_loss(self) -> None:
        popup_open = (
            isinstance(self.control, QComboBox) and self.control.view().isVisible()
        )
        if self.active and not self.hasFocus() and not popup_open:
            self.finish()

    def focusOutEvent(self, event: QFocusEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Commit when scene focus moves away from this proxy."""
        super().focusOutEvent(event)
        QTimer.singleShot(0, self, self._commit_on_focus_loss)

    def close_editor(self) -> None:
        """Remove the proxy after the current input event returns."""
        self.active = False
        self.hide()
        self.deleteLater()


class EditorKeys(QObject):
    """Keep editor shortcuts local and route Tab to the form controller."""

    def __init__(self, editor: FormEditor) -> None:
        """Bind the filter to the lifetime of a single editor."""
        super().__init__(editor)
        self.editor = editor

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802  # PY-NAME-6: Qt override.
        """Handle editor navigation before Qt focus traversal."""
        if self.editor.active and event.type() in (
            QEvent.Type.KeyPress,
            QEvent.Type.ShortcutOverride,
        ):
            key_event = cast(QKeyEvent, event)
            key = key_event.key()
            if event.type() == QEvent.Type.ShortcutOverride:
                if key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab, Qt.Key.Key_Escape):
                    event.accept()
                    return True
            elif key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
                backward = key == Qt.Key.Key_Backtab or bool(
                    key_event.modifiers() & Qt.KeyboardModifier.ShiftModifier
                )
                self.editor.step(-1 if backward else 1)
                return True
            elif key == Qt.Key.Key_Escape:
                self.editor.finish(commit=False)
                return True
            elif (
                key in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and not self.editor.field.multiline
            ):
                if (
                    isinstance(self.editor.control, QComboBox)
                    and self.editor.control.view().isVisible()
                ):
                    return False
                self.editor.commit_later()
                return True
        return super().eventFilter(watched, event)
