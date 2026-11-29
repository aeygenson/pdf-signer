"""Open converted documents and manage their progress dialog."""

from pathlib import Path
from threading import Event
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Qt, QThreadPool, Slot
from PySide6.QtWidgets import QApplication, QLabel, QProgressDialog

from pdf_signer.core.convert import convert_to_pdf
from pdf_signer.core.converter_find import find_converter
from pdf_signer.core.document import PdfDocument, PdfOpenError
from pdf_signer.i18n import tr

from .convert_worker import Conversion, ConvertOutcome, ConvertWorker

if TYPE_CHECKING:
    from .main_window import MainWindow


class ConvertActions(QObject):
    """Own the current conversion job and apply its result on the GUI thread."""

    def __init__(self, window: MainWindow) -> None:
        """Connect application shutdown to cancellation of the current job."""
        super().__init__(window)
        self._window = window
        self._pool = QThreadPool(self)
        self._cancel: Event | None = None
        self._source: Path | None = None
        self._dialog: QProgressDialog | None = None
        self.convert: Conversion | None = None
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.shutdown)

    @property
    def busy(self) -> bool:
        """Return whether a job still owns the conversion workspace."""
        return self._cancel is not None

    def open(self, path: Path) -> bool:
        """Start conversion after checking for a launcher on the GUI thread."""
        if self.busy:
            return False
        converter = find_converter()
        if converter is None:
            self._window._open_error("convert.missing")
            return False

        def convert(source: Path, cancel: Event) -> bytes:
            return convert_to_pdf(source, cancel=cancel, converter=converter)

        event = Event()
        worker = ConvertWorker(path, event, self.convert or convert)
        worker.signals.done.connect(self._finished, Qt.ConnectionType.QueuedConnection)
        self._cancel = event
        self._source = path
        label = QLabel()
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setText(tr("convert.progress", name=path.name))
        dialog = QProgressDialog(
            "",
            tr("convert.cancel"),
            0,
            0,
            self._window,
        )
        dialog.setLabel(label)
        self._dialog = dialog
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.setMinimumDuration(0)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.canceled.connect(self.cancel)
        dialog.show()
        self._pool.start(worker)
        return True

    @Slot()
    def cancel(self) -> None:
        """Request cancellation and hide the dialog before cleanup finishes."""
        if self._cancel is not None:
            self._cancel.set()
        if self._dialog is not None:
            self._dialog.hide()

    @Slot()
    def shutdown(self) -> None:
        """Cancel the job and wait briefly for its subprocess group to be reaped."""
        self.cancel()
        self._pool.waitForDone(3000)

    @Slot(object)
    def _finished(self, outcome: ConvertOutcome) -> None:
        event, path, dialog = self._cancel, self._source, self._dialog
        self._cancel = self._source = self._dialog = None
        if dialog is not None:
            dialog.hide()
            dialog.deleteLater()
        if event is None or path is None:
            return
        window = self._window
        if event.is_set() or outcome.cancelled:
            window.statusBar().showMessage(tr("convert.cancelled"), 5000)
            return
        if outcome.data is None:
            window._open_error(outcome.error_key or "convert.failed")
            return
        try:
            document = PdfDocument.from_converted(outcome.data, path)
        except PdfOpenError:
            window._open_error("convert.failed")
            return
        window.set_document(document)
        window.settings.add_recent(path.absolute())
        window.save_settings()
        window._refresh_recent()
