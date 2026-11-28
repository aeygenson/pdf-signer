from functools import lru_cache

from PySide6.QtCore import QSize, QTimer
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QRadioButton, QHBoxLayout, QVBoxLayout,
)

from ..i18n import tr
from ..library.hand_fonts import clean_typed, fonts_for
from ..library.model import INITIALS, SIGNATURE, LibraryError
from ..library.render_typed import render_typed
from ..library.store import Library
from .signature_paint import THUMB_ROLE, ThumbnailDelegate, tile


class TypedDialog(QDialog):
    def __init__(self, library: Library, person_id: str, parent=None) -> None:
        super().__init__(parent)
        self.library = library
        self._preview = lru_cache(32)(render_typed)
        self.name = QLineEdit()
        self.name.setMaxLength(40)
        self.person = QComboBox()
        self.color = QComboBox()
        self.signature = QRadioButton()
        self.initials = QRadioButton()
        self.signature.setChecked(True)
        self.fonts = QListWidget()
        self.fonts.setItemDelegate(ThumbnailDelegate(self.fonts))
        self.notice = QLabel()
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        form = QFormLayout()
        self.labels = [QLabel() for _ in range(4)]
        kinds = QHBoxLayout()
        kinds.addWidget(self.signature)
        kinds.addWidget(self.initials)
        for label, field in zip(self.labels, (self.name, kinds, self.person, self.color)):
            form.addRow(label, field)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.fonts)
        layout.addWidget(self.notice)
        layout.addWidget(self.buttons)
        self.resize(550, 570)
        self._faces = []
        self._timer = QTimer(self, interval=150, singleShot=True)
        self._timer.timeout.connect(self.refresh_fonts)
        self.name.textChanged.connect(self.schedule)
        self.color.currentIndexChanged.connect(self.schedule)
        self.fonts.currentRowChanged.connect(self._check)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.retranslate(person_id)

    def retranslate(self, person_id: str | None = None) -> None:
        self.setWindowTitle(tr("typed.title"))
        for label, key in zip(self.labels, ("typed.name", "typed.kind", "typed.person", "tool.color")):
            label.setText(tr(key))
        self.signature.setText(tr("sig.signature"))
        self.initials.setText(tr("sig.initials"))
        person_id = person_id or self.person.currentData()
        color = self.color.currentData() or "blue"
        self.person.clear()
        for person in self.library.people():
            self.person.addItem(self.library.person_name(person), person.id)
        self.person.setCurrentIndex(max(0, self.person.findData(person_id)))
        self.color.clear()
        self.color.addItem(tr("tool.blue"), "blue")
        self.color.addItem(tr("tool.black"), "black")
        self.color.setCurrentIndex(self.color.findData(color))
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText(tr("typed.add"))
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("library.cancel"))
        self.refresh_fonts()

    def schedule(self) -> None:
        self._timer.start()
        self._check()

    def _check(self) -> None:
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            not self._timer.isActive() and bool(clean_typed(self.name.text())) and self.fonts.currentRow() >= 0)

    def refresh_fonts(self) -> None:
        self._timer.stop()
        old = self.fonts.currentItem()
        selected = old.text() if old else ""
        text = clean_typed(self.name.text())
        self._faces = fonts_for(text)
        self.fonts.clear()
        selected_row = 0
        for row, face in enumerate(self._faces):
            if face.family == selected:
                selected_row = row
            png = self._preview(text or tr("typed.sample"), face, self.color.currentData(), width=420)
            item = QListWidgetItem(face.family)
            item.setData(THUMB_ROLE, tile(png or b"", QSize(240, 46), self.devicePixelRatioF()))
            self.fonts.addItem(item)
        self.fonts.setCurrentRow(selected_row if self._faces else -1)
        self.notice.setText(tr("typed.no_font") if not self._faces else "")
        self.notice.setVisible(not self._faces)
        self._check()

    def accept(self) -> None:
        if self._timer.isActive():
            self.refresh_fonts()
        row, text = self.fonts.currentRow(), clean_typed(self.name.text())
        if row < 0 or not text:
            return
        try:
            png = render_typed(text, self._faces[row], self.color.currentData())
            if png is None:
                raise LibraryError("library.bad_image")
            self.library.add_item(self.person.currentData(), INITIALS if self.initials.isChecked() else SIGNATURE,
                                  png, label=text, source="typed")
        except LibraryError as error:
            QMessageBox.warning(self, tr("typed.title"), tr(error.key))
            return
        super().accept()
