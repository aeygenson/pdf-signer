"""Offer save-first sharing and apply share results on the Qt GUI thread."""

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QMimeData, QObject, Qt, QThreadPool, QUrl, Slot
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox

from pdf_signer.core.share import ShareResult, ShareService, ShareTarget
from pdf_signer.core.share.saved_file import SavedFile
from pdf_signer.i18n import tr

from .share_worker import ShareWorker

if TYPE_CHECKING:
    from .main_window import MainWindow


class Sharing(QObject):
    """Manage the Share action and its platform-provided menu."""

    def __init__(self, window: MainWindow) -> None:
        """Install the action in the File menu and toolbar."""
        super().__init__(window)
        self.window = window
        self.service = ShareService()
        self._busy = False
        self._menu_open = False
        self._path: Path | None = None
        self._saved_file: SavedFile | None = None
        self._action = window._action("share", self.start)
        window.file_menu.insertAction(window.recent_menu.menuAction(), self._action)
        window.toolbar.insertAction(window.file_slot, self._action)

    def refresh(self) -> None:
        """Update availability for the active document."""
        self._action.setEnabled(
            self.window.document is not None and not self._busy and not self._menu_open
        )

    def start(self) -> None:
        """Offer to save pending edits, then discover the share targets."""
        window = self.window
        if self._busy or self._menu_open:
            return
        if not window.pages.editing_overlay.finish_text(commit=True):
            return
        document = window.document
        if document is None:
            return
        self._busy = True
        self.refresh()
        path = document.path
        if path is None or not window.undo_stack.isClean():
            path = self._save_first(path)
            if path is None:
                self._idle()
                return
        self._path = path.absolute()
        document = window.document
        self._saved_file = document.saved_file if document is not None else None
        worker = ShareWorker(self.service)
        worker.signals.targets_ready.connect(
            self._show_menu, Qt.ConnectionType.QueuedConnection
        )
        QThreadPool.globalInstance().start(worker)

    def _save_first(self, path: Path | None) -> Path | None:
        window = self.window
        saving = window.editing.saving
        box = QMessageBox(window)
        box.setWindowTitle(tr("share.title"))
        box.setText(tr("share.need_save"))
        role = QMessageBox.ButtonRole.AcceptRole
        save = (
            box.addButton(tr("share.save"), role)
            if path is not None and path.is_file()
            else None
        )
        save_as = box.addButton(tr("share.save_as"), role)
        cancel = box.addButton(QMessageBox.StandardButton.Cancel)
        cancel.setText(tr("share.cancel"))
        box.setDefaultButton(save_as)
        box.setEscapeButton(cancel)
        box.exec()
        clicked = box.clickedButton()
        box.deleteLater()
        if clicked is save_as:
            saved = saving.save_as()
        elif save is not None and clicked is save:
            saved = saving.save()
        else:
            return None
        if not saved:
            return None
        document = window.document
        if document is None or document.path is None:
            window._open_error("share.error.file")
            return None
        return document.path

    def _idle(self) -> None:
        self._busy = False
        self.refresh()

    def _current_path(self) -> Path | None:
        document = self.window.document
        if (
            document is not None
            and document.path is not None
            and self.window.undo_stack.isClean()
        ):
            return document.path.absolute()
        return None

    @Slot(list)
    def _show_menu(self, targets: list[ShareTarget]) -> None:
        if self._path != self._current_path() or not self.window.isVisible():
            self._idle()
            return
        menu = QMenu(self.window)
        menu.setToolTipsVisible(True)
        webmail_hint = "share.hint.webmail"
        if not targets:
            menu.addAction(tr("share.none")).setEnabled(False)
        hint_shown = False
        for target in targets:
            if target.hint_key == webmail_hint and not hint_shown:
                menu.addAction(tr(webmail_hint)).setEnabled(False)
                hint_shown = True
            self._add_target(menu, target)
        menu.aboutToHide.connect(menu.deleteLater)
        menu.aboutToHide.connect(self._menu_hidden)
        button = self.window.toolbar.widgetForAction(self._action)
        if button is not None and button.isVisible():
            position = button.mapToGlobal(button.rect().bottomLeft())
        else:
            position = self.window.mapToGlobal(self.window.rect().center())
        self._menu_open = True
        self._idle()
        menu.popup(position)

    @Slot()
    def _menu_hidden(self) -> None:
        self._menu_open = False
        self.refresh()

    def _add_target(self, menu: QMenu, target: ShareTarget) -> None:
        label = tr(target.label_key)
        if len(target.choices) > 1:
            submenu = menu.addMenu(label)
            action = submenu.menuAction()
            for choice in target.choices:
                submenu.addAction(
                    choice.label.replace("&", "&&"),
                    partial(self._share, target.id, choice.id),
                )
        else:
            choice_id = next((choice.id for choice in target.choices), None)
            action = menu.addAction(label, partial(self._share, target.id, choice_id))
        if target.hint_key is not None:
            action.setToolTip(tr(target.hint_key))

    def _share(self, target_id: str, choice: str | None) -> None:
        if self._busy:
            return
        if not self.window.pages.editing_overlay.finish_text(commit=True):
            return
        path = self._path
        saved_file = self._saved_file
        document = self.window.document
        if (
            path is None
            or path != self._current_path()
            or saved_file is None
            or document is None
            or saved_file != document.saved_file
        ):
            self.window._open_error("share.error.file")
            return
        self._busy = True
        self.refresh()
        worker = ShareWorker.share(self.service, target_id, path, choice, saved_file)
        worker.signals.share_done.connect(
            self._done, Qt.ConnectionType.QueuedConnection
        )
        QThreadPool.globalInstance().start(worker)

    @Slot(object)
    def _done(self, result: ShareResult) -> None:
        self._idle()
        if not result.ok:
            self.window._open_error(result.error_key or "share.error.failed")
            return
        if result.copy_file and self._path is not None:
            if (
                self._saved_file is None
                or SavedFile.read(self._path) != self._saved_file
            ):
                self.window._open_error("share.error.file")
                return
            url = QUrl.fromLocalFile(str(self._path))
            mime = QMimeData()
            mime.setUrls([url])
            mime.setData(
                "x-special/gnome-copied-files", b"copy\n" + url.toEncoded().data()
            )
            QApplication.clipboard().setMimeData(mime)
        notice = result.notice_key or "share.notice.started"
        self.window.statusBar().showMessage(tr(notice), 8000)
