from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QPushButton, QToolButton, QWidgetAction

from ..i18n import tr
from ..library.model import INITIALS, KINDS, LibraryItem
from ..library.store import Library
from .library_dialog import LibraryDialog
from .signature_paint import ThumbCache
from .signature_tool import SignatureTool

if TYPE_CHECKING:
    from .main_window import MainWindow


class SignatureMenu:
    def __init__(self, window: "MainWindow", library: Library, tool: SignatureTool) -> None:
        self.window, self.library, self.tool = window, library, tool
        self.thumbs = ThumbCache(library)
        self.button = QToolButton()
        self.menu = QMenu(self.button)
        self.button.setMenu(self.menu)
        self.button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        window.toolbar.insertWidget(window.tool_slot, self.button)
        window.edit_menu.addAction(window._action("library.manage", self.manage))
        self.menu.aboutToShow.connect(self.rebuild)
        library.changed.connect(self.rebuild)

    def manage(self) -> None:
        dialog = LibraryDialog(self.library, self.window)
        dialog.exec()
        dialog.deleteLater()

    def retranslate(self) -> None:
        self.button.setText(tr("tool.signature"))
        self.button.setEnabled(self.window.document is not None)
        self.rebuild()

    def rebuild(self) -> None:
        self.menu.clear()
        for person in self.library.people():
            self.menu.addSection(self.library.person_name(person))
            items = self.library.items(person.id)
            if not items:
                self.menu.addAction(tr("library.empty")).setEnabled(False)
            for kind in KINDS:
                for item in (entry for entry in items if entry.kind == kind):
                    self._add(item)
        self.menu.addSeparator()
        self.menu.addAction(tr("library.manage"), self.manage)

    def _add(self, item: LibraryItem) -> None:
        action = QWidgetAction(self.menu)
        row = QPushButton(self.menu)
        row.setFlat(True)
        kind = tr("sig.initials" if item.kind == INITIALS else "sig.signature")
        row.setAccessibleName(f"{item.label} — {kind}")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(8, 4, 8, 4)
        thumb, title, key = QLabel(), QLabel(f"{item.label}\n{kind}"), QLabel(item.hotkey or "")
        title.setTextFormat(Qt.TextFormat.PlainText)
        palette = key.palette()
        palette.setColor(QPalette.ColorRole.WindowText,
                         palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText))
        key.setPalette(palette)
        thumb.setPixmap(self.thumbs.get(item, self.menu.devicePixelRatioF()))
        for label in (thumb, title, key):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            layout.addWidget(label, 1 if label is title else 0)
        row.clicked.connect(lambda: self._choose(item.id))
        action.setDefaultWidget(row)
        self.menu.addAction(action)

    def _choose(self, item_id: str) -> None:
        self.menu.close()
        self.tool.arm(item_id)
