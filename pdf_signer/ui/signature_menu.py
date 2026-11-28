from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPalette
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QToolButton, QVBoxLayout, QWidget, QWidgetAction

from ..i18n import tr
from ..library.model import INITIALS, KINDS, LibraryItem
from ..library.store import Library
from .library_dialog import LibraryDialog
from .scan_dialog import ScanDialog
from .signature_paint import ThumbCache
from .signature_tool import SignatureTool

if TYPE_CHECKING:
    from .main_window import MainWindow


class SignatureRow(QWidget):
    def __init__(self, menu, action, item, pixmap) -> None:
        super().__init__(menu)
        self.menu, self.action = menu, action
        self._pressed = False
        kind = tr("sig.initials" if item.kind == INITIALS else "sig.signature")
        self.setAccessibleName(f"{item.label} — {kind}")
        self.setMouseTracking(True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        thumb, self.title, self.kind, self.key = QLabel(), QLabel(), QLabel(kind), QLabel(item.hotkey or "")
        thumb.setPixmap(pixmap)
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        title = self.title.fontMetrics().elidedText(item.label, Qt.TextElideMode.ElideRight, 260)
        self.title.setText(title)
        if title != item.label:
            self.title.setToolTip(item.label)
            self.setToolTip(item.label)
        font = self.kind.font()
        if font.pointSizeF() > 0:
            font.setPointSizeF(font.pointSizeF() * .85)
        elif font.pixelSize() > 0:
            font.setPixelSize(max(1, round(font.pixelSize() * .85)))
        self.kind.setFont(font)
        details = QVBoxLayout()
        details.setSpacing(1)
        details.addWidget(self.title)
        details.addWidget(self.kind)
        for label in (thumb, self.title, self.kind, self.key):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(thumb)
        layout.addLayout(details, 1)
        layout.addWidget(self.key, alignment=Qt.AlignmentFlag.AlignRight)
        menu.hovered.connect(self.update_selection)
        self.update_selection()

    def update_selection(self, *_args) -> None:
        active = self.menu.activeAction() is self.action
        palette = self.palette()
        role = QPalette.ColorRole.HighlightedText if active else QPalette.ColorRole.WindowText
        text = palette.color(role)
        dim = palette.color(QPalette.ColorRole.Highlight if active else QPalette.ColorRole.Window)
        dim.setRgbF(.76 * text.redF() + .24 * dim.redF(),
                    .76 * text.greenF() + .24 * dim.greenF(),
                    .76 * text.blueF() + .24 * dim.blueF())
        for label, color in ((self.title, text), (self.kind, dim), (self.key, text)):
            label_palette = label.palette()
            label_palette.setColor(QPalette.ColorRole.WindowText, color)
            label.setPalette(label_palette)
        self.update()

    def paintEvent(self, event) -> None:
        if self.menu.activeAction() is self.action:
            painter = QPainter(self)
            color = self.palette().highlight().color()
            painter.fillRect(self.rect(), color.darker(115) if self._pressed else color)

    def enterEvent(self, event) -> None:
        self.menu.setActiveAction(self.action)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self.menu.setActiveAction(self.action)
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = False
            self.update()
            if self.rect().contains(event.position().toPoint()):
                self.action.trigger()


class SignatureMenu:
    def __init__(self, window: "MainWindow", library: Library, tool: SignatureTool) -> None:
        self.window, self.library, self.tool = window, library, tool
        self.thumbs = ThumbCache(library)
        self.button = QToolButton()
        self.menu = QMenu(self.button)
        self.button.setMenu(self.menu)
        self.button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.status = QLabel()
        window.statusBar().addPermanentWidget(self.status)
        window.toolbar.insertWidget(window.tool_slot, self.button)
        window.edit_menu.addAction(window._action("library.manage", self.manage))
        self.menu.aboutToShow.connect(self.rebuild)
        library.changed.connect(self.rebuild)

    def manage(self) -> None:
        cutout = self.cut_from_document if self.window.document is not None else None
        dialog = LibraryDialog(self.library, self.window, cut_from_document=cutout)
        dialog.exec()
        dialog.deleteLater()

    def cut_from_document(self, parent, person_id: str | None) -> None:
        document = self.window.document
        if document is None or person_id is None:
            return
        dialog = ScanDialog(self.library, person_id, parent)
        if dialog.open_document(document, self.window.pages.current_page):
            dialog.exec()
        dialog.deleteLater()

    def retranslate(self) -> None:
        self.button.setText(tr("tool.signature"))
        error = self.library.open_error
        self.button.setEnabled(self.window.document is not None or error is not None)
        self.status.setText(tr(error) if error else "")
        self.status.setVisible(error is not None)
        self.rebuild()

    def rebuild(self) -> None:
        self.menu.clear()
        if error := self.library.open_error:
            self.menu.addAction(tr(error)).setEnabled(False)
            self.menu.addSeparator()
            self.menu.addAction(tr("library.manage"), self.manage)
            return
        for person in self.library.people():
            self.menu.addSection(self.library.person_name(person))
            items = self.library.items(person.id)
            if not items:
                self.menu.addAction(tr("library.empty")).setEnabled(False)
            for kind in KINDS:
                for item in (entry for entry in items if entry.kind == kind):
                    self._add(item)
        self.menu.addSeparator()
        action = self.menu.addAction(tr("scan.from_document"), self.cut_from_menu)
        action.setEnabled(self.window.document is not None)
        self.menu.addAction(tr("library.manage"), self.manage)

    def cut_from_menu(self) -> None:
        self.cut_from_document(self.window, self.library.people()[0].id)

    def _add(self, item: LibraryItem) -> None:
        action = QWidgetAction(self.menu)
        action.setText(item.label)
        action.triggered.connect(lambda: self._choose(item.id))
        action.setDefaultWidget(SignatureRow(self.menu, action, item,
                                             self.thumbs.get(item, self.menu.devicePixelRatioF())))
        self.menu.addAction(action)

    def _choose(self, item_id: str) -> None:
        self.menu.close()
        self.tool.arm(item_id)
