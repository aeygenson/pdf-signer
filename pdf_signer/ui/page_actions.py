from typing import TYPE_CHECKING

from PySide6.QtCore import QItemSelectionModel, QPoint, Qt
from PySide6.QtWidgets import QMenu, QMessageBox

from ..core.pageops import DeletePages, RotatePages
from ..i18n import tr

if TYPE_CHECKING:
    from .main_window import MainWindow


class PageActions:
    def __init__(self, window: "MainWindow") -> None:
        self.window = window
        self.menu = QMenu(window)
        window.menuBar().insertMenu(window.actions["settings"], self.menu)
        self.thumbnail_click = False
        self.keys = ("page.left", "page.right", "page.delete")
        for key, handler, shortcuts in zip(
            self.keys, (lambda: self.rotate(-90), lambda: self.rotate(90), self.delete),
            (("Ctrl+Shift+L",), ("Ctrl+Shift+R",), ()),
        ):
            self.menu.addAction(window._action(key, handler, shortcuts))
        thumbnails = window.thumbnails
        thumbnails.page_selected.connect(self.go_to)
        thumbnails.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        thumbnails.view.customContextMenuRequested.connect(self.context_menu)

    def go_to(self, index: int) -> None:
        self.thumbnail_click = True
        try:
            self.window.pages.go_to(index)
        finally:
            self.thumbnail_click = False

    def current_changed(self, index: int) -> None:
        if not self.thumbnail_click:
            self.select_row(index)

    def select_row(self, index: int) -> None:
        thumbnails = self.window.thumbnails
        row = thumbnails.model.index(index)
        if row.isValid():
            thumbnails.view.selectionModel().setCurrentIndex(
                row, QItemSelectionModel.SelectionFlag.ClearAndSelect)

    def context_menu(self, point: QPoint) -> None:
        view = self.window.thumbnails.view
        index = view.indexAt(point)
        if not index.isValid():
            return
        if not view.selectionModel().isSelected(index):
            self.select_row(index.row())
        menu = QMenu(view)
        menu.addActions([self.window.actions[key] for key in self.keys])
        menu.exec(view.viewport().mapToGlobal(point))
        menu.deleteLater()

    def targets(self) -> list[int]:
        document = self.window.document
        rows = self.window.thumbnails.view.selectionModel().selectedRows()
        indexes = [row.row() for row in rows] or [self.window.pages.current_page]
        return [document.source_index(index) for index in indexes]

    def reload(self, source: int) -> None:
        window = self.window
        index = window.document.display_index(source)
        window.search_bar.clear_and_hide()
        window.thumbnails.model.set_document(window.document)
        window.pages.reload_layout(index)
        window.update_page(window.pages.current_page)

    def rotate(self, delta: int) -> None:
        window = self.window
        if not window.pages.overlay.finish_text(True):
            return
        source = window.document.source_index(window.pages.current_page)
        window.undo_stack.push(RotatePages(window.document, self.targets(), delta,
                                          lambda: self.reload(source), self.failed))

    def delete(self) -> None:
        window = self.window
        if not window.pages.overlay.finish_text(True):
            return
        targets = self.targets()
        if len(targets) == window.document.page_count:
            window._open_error("page.keep_one")
            return
        count = sum(len(window.pages.overlay.model.items_on(page)) for page in targets)
        if count and QMessageBox.question(
            window, tr("page.title"), tr("page.delete_with_items", pages=len(targets), items=count),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        source = window.document.source_index(window.pages.current_page)
        window.undo_stack.push(DeletePages(window.document, targets, lambda: self.reload(source), self.failed))

    def failed(self) -> None:
        self.window._open_error("page.failed")

    def retranslate(self) -> None:
        self.menu.setTitle(tr("page.menu"))
        self.menu.setEnabled(self.window.document is not None)
        for key in self.keys:
            self.window.actions[key].setEnabled(self.window.document is not None)
