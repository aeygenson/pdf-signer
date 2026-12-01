"""Advance GUI-thread PDF extraction through single-page timer callbacks."""

import logging

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from pdf_signer.core.export import ExportCancelled, ExportError, Guard
from pdf_signer.core.export.extract import Extractor
from pdf_signer.core.export.model import ExportJob

log = logging.getLogger(__name__)


class ExportStepper(QObject):
    """Own the timer and close the snapshot on every terminal path."""

    progress = Signal(int, int)
    finished = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, job: ExportJob, guard: Guard, parent: QObject) -> None:
        """Keep the input bytes until the first GUI event loop tick."""
        super().__init__(parent)
        self._job: ExportJob | None = job
        self._guard = guard
        self._extractor: Extractor | None = None
        self._page = 0
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        """Schedule extraction on the GUI event loop."""
        self._timer.start(0)

    def stop(self) -> None:
        """Release the timer and document without emitting an outcome."""
        self._timer.stop()
        self._job = None
        if self._extractor is not None:
            self._extractor.close()
            self._extractor = None

    @Slot()
    def _tick(self) -> None:
        try:
            self._advance()
        except ExportCancelled:
            self.stop()
            self.cancelled.emit()
        except ExportError as error:
            self.stop()
            self.failed.emit(error.key)
        except MemoryError:
            self.stop()
            self.failed.emit("export.too_large")
        except (
            Exception
        ) as error:  # PY-ERR-2: Report unexpected extraction failures to the UI.
            log.exception(  # noqa: LOG007  # PY-LOG-3: Tracebacks may include sensitive document data.
                "Export extraction failed (%s)", type(error).__name__, exc_info=False
            )
            self.stop()
            self.failed.emit("export.failed")

    def _advance(self) -> None:
        self._guard.check()
        if self._job is not None:
            self._extractor = Extractor(self._job, self._guard)
            self._job = None
        extractor = self._extractor
        if extractor is None:
            return
        done = extractor.step()
        self._page += 1
        self.progress.emit(self._page, extractor.pages_total)
        if self._extractor is None:
            return  # A modal progress update may dispatch a window close.
        self._guard.check()
        if done:
            content = extractor.content()
            self.stop()
            self.finished.emit(content)
        else:
            self.start()
