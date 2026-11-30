"""Deliver Qt file-open events once the main window is ready."""

from pathlib import Path
from typing import TYPE_CHECKING, cast

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtGui import QFileOpenEvent

from pdf_signer.core.convert import is_convertible

if TYPE_CHECKING:
    from .main_window import MainWindow


class FileOpenFilter(QObject):
    """Queue early document requests and dispatch them outside the event filter."""

    def __init__(self, parent: QObject | None = None) -> None:
        """Start with no window and an empty queue."""
        super().__init__(parent)
        self._window: MainWindow | None = None
        self._pending: list[Path | None] = []

    def attach(self, window: MainWindow) -> None:
        """Attach the window and schedule pending requests in arrival order."""
        self._window = window
        for path in self._pending:
            self._schedule(window, path)
        self._pending.clear()

    def eventFilter(self, _watched: QObject, event: QEvent) -> bool:  # noqa: N802  # PY-NAME-6: Qt override.
        """Consume file-open events and leave other Qt events alone."""
        if event.type() != QEvent.Type.FileOpen:
            return False
        file = cast(QFileOpenEvent, event).file()
        if file:
            path = Path(file)
            request = (
                path if path.suffix.lower() == ".pdf" or is_convertible(path) else None
            )
            if self._window is not None:
                self._schedule(self._window, request)
            elif len(self._pending) < 8:
                self._pending.append(request)
        return True

    def _schedule(self, window: MainWindow, path: Path | None) -> None:
        def deliver() -> None:
            if path is None:
                window._open_error("error.invalid")
            else:
                window.open_pdf(path)

        QTimer.singleShot(0, window, deliver)
