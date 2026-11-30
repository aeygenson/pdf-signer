"""Deliver Qt file-open events once the main window is ready."""

from collections import deque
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
        self._pending: deque[Path | None] = deque()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._deliver)

    def attach(self, window: MainWindow) -> None:
        """Attach the window and schedule pending requests in arrival order."""
        self._window = window
        if self._pending:
            self._timer.start(0)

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
            if self._window is not None or len(self._pending) < 8:
                self._pending.append(request)
                if self._window is not None and len(self._pending) == 1:
                    self._timer.start(0)
        return True

    def _deliver(self) -> None:
        window = self._window
        if window is None:
            return
        # A modal dialog can close before the surrounding save or open is done.
        if window.editing.saving.document_operation_active:
            self._timer.start(50)
            return
        # Keep the head queued through delivery so a nested event cannot rearm it.
        path = self._pending[0]
        try:
            if path is None:
                window._open_error("error.invalid")
            else:
                window.open_pdf(path)
        finally:
            self._pending.popleft()
            if self._pending:
                self._timer.start(0)
