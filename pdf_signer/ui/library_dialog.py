from collections.abc import Callable

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QVBoxLayout,
)

from ..i18n import tr, translator
from ..library.model import HOTKEYS, INITIALS, KINDS, LibraryError
from ..library.store import Library
from .library_people import LibraryPeople, confirm_delete, request_name
from .scan_dialog import ScanDialog
from .signature_paint import THUMB_ROLE, ThumbCache, ThumbnailDelegate
from .typed_dialog import TypedDialog

_ID = Qt.ItemDataRole.UserRole


class LibraryDialog(QDialog):
    def __init__(self, library: Library, parent=None, *, cut_from_document: Callable | None = None) -> None:
        super().__init__(parent)
        self.library = library
        self._cut_from_document = cut_from_document
        self.thumbs = ThumbCache(library)
        self.people = QListWidget()
        self.items = QListWidget()
        self.items.setItemDelegate(ThumbnailDelegate(self.items))
        self.hotkey, self.owner = QComboBox(), QComboBox()
        self.hotkey_label, self.owner_label, self.hint = QLabel(), QLabel(), QLabel()
        self.hint.setWordWrap(True)
        self.people_label, self.items_label = QLabel(), QLabel()
        self.people_ops = LibraryPeople(self, library)
        self._labels: list[tuple[QPushButton, str]] = []
        people_layout, items_layout = QVBoxLayout(), QVBoxLayout()
        people_layout.addWidget(self.people_label)
        people_layout.addWidget(self.people)
        people_layout.addLayout(self._row(
            ("library.add", self.people_ops.add), ("library.rename", self.people_ops.rename),
            ("library.delete", self.people_ops.delete)))
        people_layout.addLayout(self._row(
            ("library.up", lambda: self.people_ops.move(-1)), ("library.down", lambda: self.people_ops.move(1))))
        items_layout.addWidget(self.items_label)
        items_layout.addWidget(self.items)
        items_layout.addLayout(self._row(("typed.open", self.create_typed), ("scan.title", self.create_scan)))
        cutout = self._row(("scan.from_document", self.create_document_cutout))
        cutout.itemAt(0).widget().setEnabled(cut_from_document is not None)
        items_layout.addLayout(cutout)
        items_layout.addLayout(self._row(
            ("library.rename", self.rename_item), ("library.delete", self.delete_item),
            ("library.up", lambda: self.move_item(-1)), ("library.down", lambda: self.move_item(1))))
        form = QFormLayout()
        form.addRow(self.owner_label, self.owner)
        form.addRow(self.hotkey_label, self.hotkey)
        items_layout.addLayout(form)
        columns = QHBoxLayout()
        columns.addLayout(people_layout, 1)
        columns.addLayout(items_layout, 2)
        if self.library.open_error:
            for button, _ in self._labels:
                button.setEnabled(False)
        layout = QVBoxLayout(self)
        layout.addLayout(columns)
        layout.addWidget(self.hint)
        layout.addLayout(self._row(("library.close", self.reject)))
        self.resize(750, 460)
        self.people.currentRowChanged.connect(self.refresh_items)
        self.items.currentRowChanged.connect(self.refresh_controls)
        self.owner.activated.connect(lambda _: self._run(self.move_to_person))
        self.hotkey.activated.connect(lambda _: self._run(self.assign_hotkey))
        self.library.changed.connect(self.refresh)
        translator.changed.connect(self.retranslate)
        self.retranslate()

    def _row(self, *items: tuple[str, Callable]) -> QHBoxLayout:
        row = QHBoxLayout()
        for key, operation in items:
            button = QPushButton()
            self._labels.append((button, key))
            button.clicked.connect(lambda _, callback=operation: self._run(callback))
            row.addWidget(button)
        return row

    def _run(self, operation: Callable) -> None:
        try:
            operation()
        except LibraryError as error:
            QMessageBox.warning(self, tr("library.manage"), tr(error.key))
            self.refresh_controls()

    def retranslate(self) -> None:
        self.setWindowTitle(tr("library.manage"))
        for button, key in self._labels:
            button.setText(tr(key))
        for label, key in ((self.owner_label, "library.move_to"), (self.hotkey_label, "library.hotkey"),
                           (self.hint, self.library.open_error or "library.hotkey_hint"),
                           (self.people_label, "library.people"),
                           (self.items_label, "library.items")):
            label.setText(tr(key))
        self.refresh()

    @staticmethod
    def _selected(widget: QListWidget) -> str | None:
        item = widget.currentItem()
        return item.data(_ID) if item else None

    @staticmethod
    def _select(widget: QListWidget, item_id: str | None) -> None:
        row = next((i for i in range(widget.count()) if widget.item(i).data(_ID) == item_id), 0)
        widget.setCurrentRow(row if widget.count() else -1)

    def person_id(self) -> str | None:
        return self._selected(self.people)

    def select_person(self, item_id: str) -> None:
        self._select(self.people, item_id)

    def refresh(self) -> None:
        selected = self.person_id()
        with QSignalBlocker(self.people):
            self.people.clear()
            for person in self.library.people() if self.library.open_error is None else ():
                row = QListWidgetItem(self.library.person_name(person), self.people)
                row.setData(_ID, person.id)
            self._select(self.people, selected)
        self.refresh_items()

    def refresh_items(self) -> None:
        selected = self._selected(self.items)
        items = self.library.items(self.person_id()) if self.person_id() else []
        with QSignalBlocker(self.items):
            self.items.clear()
            for kind in KINDS:
                for item in (entry for entry in items if entry.kind == kind):
                    label = tr("sig.initials" if kind == INITIALS else "sig.signature")
                    key = f"   [{item.hotkey}]" if item.hotkey else ""
                    row = QListWidgetItem(f"{item.label}{key}\n{label}", self.items)
                    row.setData(_ID, item.id)
                    row.setData(THUMB_ROLE, self.thumbs.get(item, self.devicePixelRatioF()))
            self._select(self.items, selected)
        self.refresh_controls()

    def refresh_controls(self) -> None:
        selected = self._selected(self.items)
        item = self.library.get(selected) if selected else None
        self.owner.clear()
        for person in self.library.people():
            self.owner.addItem(self.library.person_name(person), person.id)
        self.hotkey.clear()
        self.hotkey.addItem("—", None)
        self.hotkey.addItems(HOTKEYS)
        self.owner.setEnabled(item is not None)
        self.hotkey.setEnabled(item is not None)
        if item:
            self.owner.setCurrentIndex(self.owner.findData(item.person))
            self.hotkey.setCurrentIndex(HOTKEYS.index(item.hotkey) + 1 if item.hotkey else 0)

    def create_typed(self) -> None:
        if selected := self.person_id():
            dialog = TypedDialog(self.library, selected, self)
            translator.changed.connect(dialog.retranslate)
            dialog.exec()
            dialog.deleteLater()

    def rename_item(self) -> None:
        if selected := self._selected(self.items):
            label = request_name(self, "library.rename", self.library.get(selected).label)
            if label is not None:
                self.library.rename_item(selected, label)

    def create_scan(self) -> None:
        if selected := self.person_id():
            dialog = ScanDialog(self.library, selected, self)
            dialog.exec()
            dialog.deleteLater()

    def create_document_cutout(self) -> None:
        if self._cut_from_document is not None and (selected := self.person_id()):
            self._cut_from_document(self, selected)

    def delete_item(self) -> None:
        if (selected := self._selected(self.items)) and confirm_delete(self, tr("library.delete_item")):
            self.library.delete_item(selected)

    def move_item(self, delta: int) -> None:
        if selected := self._selected(self.items):
            self.library.move_item(selected, delta)

    def move_to_person(self) -> None:
        if selected := self._selected(self.items):
            self.library.assign_person(selected, self.owner.currentData())

    def assign_hotkey(self) -> None:
        if selected := self._selected(self.items):
            self.library.set_hotkey(selected, self.hotkey.currentText() if self.hotkey.currentIndex() else None)
