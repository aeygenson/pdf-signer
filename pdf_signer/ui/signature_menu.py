"""Build the signature menu and its preview rows."""

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QEnterEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPalette,
    QPixmap,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from pdf_signer.i18n import tr
from pdf_signer.library.model import INITIALS, KINDS, LibraryItem
from pdf_signer.library.store import Library

from .library_dialog import LibraryDialog
from .scan_dialog import ScanDialog
from .signature_paint import ThumbCache
from .signature_tool import SignatureTool

if TYPE_CHECKING:
    from .main_window import MainWindow


class SignatureRow(QWidget):
    """Show one signature preview, label, and optional shortcut."""

    def __init__(
        self, menu: QMenu, action: QWidgetAction, item: LibraryItem, pixmap: QPixmap
    ) -> None:
        """Create a menu row for the supplied library item."""
        super().__init__(menu)
        self.menu, self.action = menu, action
        self._pressed = False
        kind = tr("sig.initials" if item.kind == INITIALS else "sig.signature")
        self.setAccessibleName(f"{item.label} — {kind}")
        self.setMouseTracking(True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        thumb, self.title, self.kind, self.key = (
            QLabel(),
            QLabel(),
            QLabel(kind),
            QLabel(item.hotkey or ""),
        )
        thumb.setPixmap(pixmap)
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        title = self.title.fontMetrics().elidedText(
            item.label, Qt.TextElideMode.ElideRight, 260
        )
        self.title.setText(title)
        if title != item.label:
            self.title.setToolTip(item.label)
            self.setToolTip(item.label)
        font = self.kind.font()
        if font.pointSizeF() > 0:
            font.setPointSizeF(font.pointSizeF() * 0.85)
        elif font.pixelSize() > 0:
            font.setPixelSize(max(1, round(font.pixelSize() * 0.85)))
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

    def update_selection(self, *_args: object) -> None:
        """Update label colors for the row's selection state."""
        active = self.menu.activeAction() is self.action
        palette = self.palette()
        role = (
            QPalette.ColorRole.HighlightedText
            if active
            else QPalette.ColorRole.WindowText
        )
        text = palette.color(role)
        dim = palette.color(
            QPalette.ColorRole.Highlight if active else QPalette.ColorRole.Window
        )
        dim.setRgbF(
            0.76 * text.redF() + 0.24 * dim.redF(),
            0.76 * text.greenF() + 0.24 * dim.greenF(),
            0.76 * text.blueF() + 0.24 * dim.blueF(),
        )
        for label, color in ((self.title, text), (self.kind, dim), (self.key, text)):
            label_palette = label.palette()
            label_palette.setColor(QPalette.ColorRole.WindowText, color)
            label.setPalette(label_palette)
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Paint the selected menu row background."""
        if self.menu.activeAction() is self.action:
            painter = QPainter(self)
            color = self.palette().highlight().color()
            painter.fillRect(self.rect(), color.darker(115) if self._pressed else color)

    def enterEvent(self, _event: QEnterEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Make the row active when the pointer enters it."""
        self.menu.setActiveAction(self.action)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Show pressed feedback for a left click."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self.menu.setActiveAction(self.action)
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Activate the row on a left release inside its bounds."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = False
            self.update()
            if self.rect().contains(event.position().toPoint()):
                self.action.trigger()


class SignatureMenu:
    """Connect signature library entries to their placement tool."""

    def __init__(
        self, window: MainWindow, library: Library, tool: SignatureTool
    ) -> None:
        """Install the signature menu and library status indicator."""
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
        library.changed.connect(self.retranslate)

    def manage(self) -> None:
        """Open the signature library manager."""
        cutout = self.cut_from_document if self.window.document is not None else None
        dialog = LibraryDialog(self.library, self.window, cut_from_document=cutout)
        dialog.exec()
        dialog.deleteLater()

    def cut_from_document(self, parent: QWidget, person_id: str | None) -> None:
        """Start a signature cutout from the current document page."""
        document = self.window.document
        if document is None or person_id is None:
            return
        dialog = ScanDialog(self.library, person_id, parent)
        if dialog.open_document(document, self.window.pages.current_page):
            dialog.exec()
        dialog.deleteLater()

    def retranslate(self) -> None:
        """Translate the signature controls and library status."""
        self.button.setText(tr("tool.signature"))
        error = self.library.open_error
        self.button.setEnabled(self.window.document is not None or error is not None)
        message = error or self.library.notice
        self.status.setText(tr(message, **self.library.notice_args) if message else "")
        self.status.setVisible(message is not None)
        self.rebuild()

    def rebuild(self) -> None:
        """Rebuild the menu using the current library state."""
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
        action.setEnabled(
            self.window.document is not None
            and not self.library.read_only
            and bool(self.library.people())
        )
        self.menu.addAction(tr("library.manage"), self.manage)

    def cut_from_menu(self) -> None:
        """Start a cutout from the signature menu."""
        self.cut_from_document(self.window, self.library.people()[0].id)

    def _add(self, item: LibraryItem) -> None:
        action = QWidgetAction(self.menu)
        action.setText(item.label)
        action.triggered.connect(lambda: self._choose(item.id))
        action.setDefaultWidget(
            SignatureRow(
                self.menu,
                action,
                item,
                self.thumbs.get(item, self.menu.devicePixelRatioF()),
            )
        )
        self.menu.addAction(action)

    def _choose(self, item_id: str) -> None:
        self.menu.close()
        self.tool.arm(item_id)
