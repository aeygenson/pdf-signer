import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QCloseEvent, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QLabel, QMainWindow, QMessageBox, QSizePolicy,
    QSplitter, QToolBar, QVBoxLayout, QWidget,
)

from ..core.document import PdfDocument, PdfOpenError
from ..core.search import SearchHit
from ..i18n import set_language, tr, translator
from ..settings import Settings, THUMBNAIL_MAX, THUMBNAIL_MIN
from ..themes import apply_theme
from .editing import Editing
from .page_view import PageView
from .password_dialog import open_with_password
from .recent import populate_recent
from .search_bar import SearchBar
from .settings_dialog import SettingsDialog
from .thumbnails import Thumbnails

log = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.document: PdfDocument | None = None
        self.setAcceptDrops(True)
        self.resize(settings.window["w"], settings.window["h"])
        self.pages = PageView()
        self.pages.mode = settings.zoom_mode
        self.pages.set_dark(settings.dark_pages)
        self.search_bar = SearchBar(self.pages, self.search)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.search_bar)
        layout.addWidget(self.pages)
        self.thumbnails = Thumbnails()
        self.splitter = QSplitter()
        self.splitter.addWidget(self.thumbnails)
        self.splitter.addWidget(container)
        self.splitter.setCollapsible(1, False)
        self.splitter.setStretchFactor(1, 1)
        self.setCentralWidget(self.splitter)
        self._set_thumbnail_width(self._preferred_thumbnail_width() if settings.thumbnails_visible else 0)
        self.splitter.splitterMoved.connect(self._thumbnail_divider_moved)
        self.thumbnails.size_requested.connect(self.resize_thumbnails)
        self.pages.page_changed.connect(self.update_page)
        self.pages.zoom_changed.connect(self.update_zoom)
        self.pages.link_message.connect(lambda message: self.statusBar().showMessage(message, 5000))
        self.page_status = QLabel()
        self.statusBar().addWidget(self.page_status)
        self.zoom_status = QLabel()
        self.actions: dict[str, QAction] = {}
        self._build_actions()
        self._build_menus()
        self._build_toolbar()
        self.editing = Editing(self)
        translator.changed.connect(self.retranslate)
        self.retranslate()

    def _action(self, key: str, handler: Callable, shortcuts: tuple[str, ...] = (),
                checked: bool | None = None) -> QAction:
        action = QAction(self)
        action.setShortcuts(list(shortcuts))
        if checked is not None:
            action.setCheckable(True)
            action.setChecked(checked)
        action.triggered.connect(handler)
        self.actions[key] = action
        return action

    def _build_actions(self) -> None:
        self._action("open", self.choose_pdf, ("Ctrl+O",))
        self._action("quit", self.close, ("Ctrl+Q",))
        self._action("zoom_in", lambda: self.pages.zoom_by(1.2), ("Ctrl++", "Ctrl+="))
        self._action("zoom_out", lambda: self.pages.zoom_by(1 / 1.2), ("Ctrl+-",))
        self._action("fit_width", lambda: self.pages.fit("fit_width"))
        self._action("fit_page", lambda: self.pages.fit("fit_page"))
        self._action("thumbnails", self.toggle_thumbnails, ("F4",), self.settings.thumbnails_visible)
        self._action("larger_thumbnails", lambda: self.resize_thumbnails(20))
        self._action("smaller_thumbnails", lambda: self.resize_thumbnails(-20))
        self._action("dark_pages", self.toggle_dark_pages, checked=self.settings.dark_pages)
        self._action("find", self.search_bar.activate, ("Ctrl+F",))
        self._action("find_next", lambda: self.search_bar.move(1), ("F3",))
        self._action("find_previous", lambda: self.search_bar.move(-1), ("Shift+F3",))
        self._action("settings", self.open_settings)

    def _build_menus(self) -> None:
        self.file_menu = self.menuBar().addMenu("")
        self.file_menu.addAction(self.actions["open"])
        self.recent_menu = self.file_menu.addMenu("")
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.actions["quit"])
        self.edit_menu = self.menuBar().addMenu("")
        self.view_menu = self.menuBar().addMenu("")
        for key in ("find", "find_next", "find_previous"):
            self.edit_menu.addAction(self.actions[key])
        for key in ("zoom_in", "zoom_out", "fit_width", "fit_page", "thumbnails",
                    "larger_thumbnails", "smaller_thumbnails", "dark_pages"):
            self.view_menu.addAction(self.actions[key])
        self.menuBar().addAction(self.actions["settings"])

    def _build_toolbar(self) -> None:
        self.toolbar = QToolBar(self)
        self.toolbar.setMovable(False)
        self.addToolBar(self.toolbar)
        self.toolbar.addAction(self.actions["open"])
        self.file_slot = self.toolbar.addSeparator()
        self.toolbar.addAction(self.actions["zoom_out"])
        self.toolbar.addWidget(self.zoom_status)
        for key in ("zoom_in", "fit_width", "fit_page", "thumbnails"):
            self.toolbar.addAction(self.actions[key])
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.tool_slot = self.toolbar.addWidget(spacer)
        self.toolbar.addAction(self.actions["settings"])

    def retranslate(self) -> None:
        self.file_menu.setTitle(tr("file"))
        self.recent_menu.setTitle(tr("recent"))
        self.edit_menu.setTitle(tr("edit"))
        self.view_menu.setTitle(tr("view"))
        self.toolbar.setWindowTitle(tr("view").replace("&", ""))
        for key, action in self.actions.items():
            action.setText(tr(key))
        self.editing.retranslate()
        self.update_page_status()
        self.update_zoom(self.pages.zoom)
        self.pages.scene().update()
        self._refresh_recent()
        for key in ("find", "find_next", "find_previous", "zoom_in", "zoom_out", "fit_width", "fit_page"):
            self.actions[key].setEnabled(self.document is not None)

    def update_page(self, index: int) -> None:
        self.thumbnails.select_page(index)
        self.editing.pages.current_changed(index)
        self.update_page_status()

    def update_page_status(self) -> None:
        if self.document:
            self.page_status.setText(tr("page_status", page=self.pages.current_page + 1,
                                        total=self.document.page_count))
        else:
            self.page_status.clear()

    def update_zoom(self, zoom: float) -> None:
        self.zoom_status.setText(tr("zoom_status", percent=round(100 * zoom)) if self.document else "")

    def _refresh_recent(self) -> None:
        populate_recent(self.recent_menu, self.settings, self.open_pdf)

    def choose_pdf(self) -> None:
        dialog = QFileDialog(self, tr("open").replace("&", ""), "", tr("pdf_filter"))
        dialog.setOption(QFileDialog.Option.DontUseNativeDialog)
        dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
        if dialog.exec():
            self.open_pdf(Path(dialog.selectedFiles()[0]))
        dialog.deleteLater()

    def _open_error(self, key: str) -> None:
        box = QMessageBox(QMessageBox.Icon.Warning, tr("error.title"), tr(key), parent=self)
        box.addButton(tr("close"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        box.deleteLater()

    def open_pdf(self, path: Path) -> bool:
        if not self.editing.saving.confirm_discard():
            return False
        try:
            document = open_with_password(self, path)
        except PdfOpenError as error:
            self._open_error(str(error))
            return False
        if document is None:
            return False
        self.set_document(document)
        self.settings.add_recent(document.path)
        self.save_settings()
        self._refresh_recent()
        return True

    def set_document(self, document: PdfDocument, *, index: int = 0) -> None:
        previous = self.document
        self.editing.clear()
        self.search_bar.clear_and_hide()
        self.document = document
        self.thumbnails.model.set_document(document)
        self.pages.set_document(document, index)
        self.update_page(self.pages.current_page)
        if previous is not None and previous is not document:
            previous.close()
        self.retranslate()

    def search(self, query: str) -> list[SearchHit]:
        return self.document.search(query) if self.document else []

    def toggle_dark_pages(self, enabled: bool) -> None:
        self.settings.dark_pages = enabled
        self.pages.set_dark(enabled)
        self.save_settings()

    def _preferred_thumbnail_width(self) -> int:
        return self.settings.thumbnail_width or self.thumbnails.width_for_edge(self.settings.thumbnail_size)

    def _set_thumbnail_width(self, width: int) -> None:
        self.splitter.setSizes([width, max(1, self.splitter.width() - width)])

    def _thumbnail_divider_moved(self) -> None:
        width = self.splitter.sizes()[0]
        self.settings.thumbnails_visible = width > 0
        self.actions["thumbnails"].setChecked(width > 0)
        if width:
            self.settings.thumbnail_width = width
            self.settings.thumbnail_size = self.thumbnails.view.iconSize().width()

    def toggle_thumbnails(self, enabled: bool) -> None:
        self._set_thumbnail_width(self._preferred_thumbnail_width() if enabled else 0)
        self._thumbnail_divider_moved()
        self.save_settings()

    def resize_thumbnails(self, delta: int) -> None:
        size = max(THUMBNAIL_MIN, min(THUMBNAIL_MAX, self.settings.thumbnail_size + delta))
        self._set_thumbnail_width(self.thumbnails.width_for_edge(size))
        self._thumbnail_divider_moved()
        self.save_settings()

    def open_settings(self) -> None:
        dialog = SettingsDialog(self.settings, self)
        dialog.changed.connect(self.apply_settings)
        dialog.exec()
        dialog.deleteLater()

    def apply_settings(self) -> None:
        set_language(self.settings.language)
        apply_theme(QApplication.instance(), self.settings.theme)
        self.actions["dark_pages"].setChecked(self.settings.dark_pages)
        self.pages.set_dark(self.settings.dark_pages)
        self.save_settings()

    def save_settings(self) -> None:
        self.settings.zoom_mode = self.pages.mode
        if not self.isMaximized():
            self.settings.window.update(w=self.width(), h=self.height())
        try:
            self.settings.save()
        except (OSError, ValueError):
            log.warning("Could not save settings")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        for url in event.mimeData().urls():
            if url.isLocalFile():
                path = Path(url.toLocalFile())
                if path.suffix.lower() == ".pdf":
                    if self.open_pdf(path):
                        event.acceptProposedAction()
                    return
        self._open_error("error.invalid")

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self.editing.saving.confirm_discard():
            event.ignore()
            return
        self.editing.clear()
        self.save_settings()
        self.pages.renders.reset()
        self.thumbnails.model.timer.stop()
        if self.document:
            self.pages.document = None
            self.thumbnails.model.document = None
            self.document.close()
            self.document = None
        super().closeEvent(event)
