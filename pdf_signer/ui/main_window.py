"""Coordinate the document viewer, editing tools, and application settings."""

import logging
from collections.abc import Callable
from pathlib import Path
from typing import cast

from PySide6.QtGui import QAction, QCloseEvent, QDragEnterEvent, QDropEvent, QUndoStack
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QSplitter,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from pdf_signer.core.convert import is_convertible
from pdf_signer.core.document import PdfDocument, PdfOpenError
from pdf_signer.core.search import SearchHit
from pdf_signer.i18n import set_language, tr, translator
from pdf_signer.settings import Settings
from pdf_signer.themes import apply_theme

from . import viewer_actions
from .convert_actions import ConvertActions
from .editing import Editing
from .export_actions import ExportActions
from .page_view import PageView
from .password_dialog import open_with_password
from .recent import populate_recent
from .search_bar import SearchBar
from .settings_dialog import SettingsDialog
from .shortcuts import sequences
from .thumbnail_layout import (
    preferred_thumbnail_width,
    remember_thumbnail_width,
    resize_thumbnails,
    set_thumbnail_width,
    toggle_thumbnails,
)
from .thumbnails import Thumbnails
from .toolbar_style import ToolbarStyle

log = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """Host the PDF viewer, thumbnails, and editing controls."""

    undo_stack: QUndoStack
    file_menu: QMenu
    recent_menu: QMenu
    edit_menu: QMenu
    view_menu: QMenu
    toolbar: QToolBar
    toolbar_style: ToolbarStyle
    file_slot: QAction
    tool_slot: QAction

    def __init__(self, settings: Settings) -> None:
        """Build the main window and wire its controllers."""
        super().__init__()
        self.settings = settings
        self.document: PdfDocument | None = None
        self.setAcceptDrops(True)
        self.resize(settings.window["w"], settings.window["h"])
        self.pages = PageView()
        self.pages.mode = settings.zoom_mode
        self.pages.set_dark(dark=settings.dark_pages)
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
        self.splitter.setCollapsible(1, False)  # noqa: FBT003  # PY-DEF-3: Keep Qt's positional flag.
        self.splitter.setStretchFactor(1, 1)
        self.setCentralWidget(self.splitter)
        set_thumbnail_width(
            self, preferred_thumbnail_width(self) if settings.thumbnails_visible else 0
        )
        self.splitter.splitterMoved.connect(self._thumbnail_divider_moved)
        self.thumbnails.size_requested.connect(self.resize_thumbnails)
        self.pages.page_changed.connect(self.update_page)
        self.pages.zoom_changed.connect(self.update_zoom)
        self.pages.link_message.connect(
            lambda message: self.statusBar().showMessage(message, 5000)
        )
        self.page_status = QLabel()
        self.statusBar().addWidget(self.page_status)
        self.zoom_status = QLabel()
        self.actions: dict[str, QAction] = {}  # type: ignore[assignment]  # PY-TYPE-4: Keep the existing window action registry that shadows the Qt method.
        viewer_actions.register_viewer_actions(self)
        viewer_actions.build_menus(self)
        viewer_actions.build_toolbar(self)
        self.editing = Editing(self)
        self.converting = ConvertActions(self)
        self.exporting = ExportActions(self)
        self.toolbar_style = ToolbarStyle(self)
        translator.changed.connect(self.retranslate)
        self.retranslate()

    def _action(
        self,
        key: str,
        handler: Callable[..., object],
        shortcuts: tuple[str, ...] = (),
        *,
        checked: bool | None = None,
    ) -> QAction:
        action = QAction(self)
        action.setShortcuts(sequences(key, shortcuts))
        if checked is not None:
            action.setCheckable(True)
            action.setChecked(checked)
        action.triggered.connect(handler)
        self.actions[key] = action
        return action

    def retranslate(self) -> None:
        """Translate actions and refresh document-dependent controls."""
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
        for key in (
            "find",
            "find_next",
            "find_previous",
            "zoom_in",
            "zoom_out",
            "fit_width",
            "fit_page",
            "export",
        ):
            self.actions[key].setEnabled(self.document is not None)
        self.toolbar_style.refresh()

    def update_page(self, index: int) -> None:
        """Synchronize the thumbnail selection and page status."""
        self.thumbnails.select_page(index)
        self.editing.pages.current_changed(index)
        self.update_page_status()

    def update_page_status(self) -> None:
        """Display the current page number and total page count."""
        if self.document:
            self.page_status.setText(
                tr(
                    "page_status",
                    page=self.pages.current_page + 1,
                    total=self.document.page_count,
                )
            )
        else:
            self.page_status.clear()

    def update_zoom(self, zoom: float) -> None:
        """Show the current zoom percentage when a document is open."""
        self.zoom_status.setText(
            tr("zoom_status", percent=round(100 * zoom)) if self.document else ""
        )

    def _refresh_recent(self) -> None:
        populate_recent(self.recent_menu, self.settings, self.open_pdf)

    def _open_error(self, key: str) -> None:
        box = QMessageBox(
            QMessageBox.Icon.Warning, tr("error.title"), tr(key), parent=self
        )
        box.addButton(tr("close"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        box.deleteLater()

    def open_pdf(self, path: Path) -> bool:
        """Open a PDF or start conversion after confirming discard."""
        with self.editing.saving.document_operation():
            if self.converting.busy or not self.editing.saving.confirm_discard():
                return False
            if is_convertible(path):
                return self.converting.open(path)
            try:
                document = open_with_password(self, path)
            except PdfOpenError as error:
                self._open_error(str(error))
                return False
            if document is None:
                return False
            self.set_document(document)
            self.settings.add_recent(cast(Path, document.path))
            self.save_settings()
            self._refresh_recent()
            return True

    def set_document(self, document: PdfDocument, *, index: int = 0) -> None:
        """Replace the active document and reset the viewer and editor."""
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
        """Search the current document, if one is open."""
        return self.document.search(query) if self.document else []

    def toggle_dark_pages(self, *, enabled: bool) -> None:
        """Apply the dark page setting and save it."""
        self.settings.dark_pages = enabled
        self.pages.set_dark(dark=enabled)
        self.save_settings()

    def _thumbnail_divider_moved(self) -> None:
        remember_thumbnail_width(self)

    def toggle_thumbnails(self, *, enabled: bool) -> None:
        """Show or hide the thumbnail pane and save its state."""
        toggle_thumbnails(self, enabled=enabled)

    def resize_thumbnails(self, delta: int) -> None:
        """Resize the thumbnail pane within the supported limits."""
        resize_thumbnails(self, delta)

    def open_settings(self) -> None:
        """Open the application settings dialog."""
        dialog = SettingsDialog(self.settings, self)
        dialog.changed.connect(self.apply_settings)
        dialog.exec()
        dialog.deleteLater()

    def apply_settings(self) -> None:
        """Apply the current language, palette, toolbar, and page preferences."""
        set_language(cast(str, self.settings.language))
        apply_theme(cast(QApplication, QApplication.instance()), self.settings.theme)
        self.toolbar_style.apply()
        self.actions["dark_pages"].setChecked(self.settings.dark_pages)
        self.pages.set_dark(dark=self.settings.dark_pages)
        self.save_settings()

    def save_settings(self, *, raise_on_error: bool = False) -> None:
        """Persist the current settings and window size."""
        self.settings.zoom_mode = self.pages.mode
        if not self.isMaximized():
            self.settings.window.update(w=self.width(), h=self.height())
        try:
            self.settings.save()
        except OSError, ValueError:
            if raise_on_error:
                raise
            log.warning("Could not save settings")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Accept drags containing URLs."""
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Open the first dropped local file."""
        viewer_actions.open_dropped_pdf(self, event)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802  # PY-NAME-6: Qt override.
        """Confirm unsaved edits before closing the window."""
        with self.editing.saving.document_operation():
            if not self.editing.saving.confirm_discard():
                event.ignore()
                return
            self.converting.cancel()
            self.exporting.shutdown()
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
