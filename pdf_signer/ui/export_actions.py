"""Coordinate export dialogs, the GUI snapshot, and the file writer."""

import logging
from pathlib import Path
from threading import Event
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Qt, QThreadPool, Signal, Slot
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox, QProgressDialog

from pdf_signer.core.export import ExportContent, ExportError, ExportFormat, Guard
from pdf_signer.core.export.model import ExportJob
from pdf_signer.core.export.snapshot import make_job
from pdf_signer.core.export.writer import check_destination
from pdf_signer.core.save import SaveError
from pdf_signer.i18n import tr

from .export_dialog import ExportDialog
from .export_stepper import ExportStepper
from .export_worker import ExportOutcome, ExportTarget, ExportWriteWorker

if TYPE_CHECKING:
    from .main_window import MainWindow

log = logging.getLogger(__name__)


class ExportActions(QObject):
    """Manage a single export owned by the main window."""

    completed = Signal(object)

    def __init__(self, window: MainWindow) -> None:
        """Register the File menu action and allocate the writer pool."""
        super().__init__(window)
        self._window = window
        self._pool = QThreadPool(self)
        self._choosing = False
        self._guard: Guard | None = None
        self._target: ExportTarget | None = None
        self._closing = False
        self._stepper: ExportStepper | None = None
        self._progress: QProgressDialog | None = None
        action = window._action("export", self.export)
        window.file_menu.insertAction(window.recent_menu.menuAction(), action)

    @property
    def busy(self) -> bool:
        """Return whether a dialog or export job owns the exporter."""
        return self._choosing or self._guard is not None

    def export(self) -> None:
        """Finish pending editing and ask for the format and output path."""
        window = self._window
        if self.busy or window.document is None or window.converting.busy:
            return
        self._choosing = True
        try:
            with window.editing.saving.document_operation():
                if not window.editing.finish_edits():
                    return
                dialog = ExportDialog(window)
                try:
                    if dialog.exec() != QDialog.DialogCode.Accepted:
                        return
                    fmt = dialog.selected_format()
                finally:
                    dialog.deleteLater()
                target = self._choose_path(fmt)
                if target is not None:
                    self._start(fmt, target)
        finally:
            self._choosing = False

    def _choose_path(self, fmt: ExportFormat) -> Path | None:
        window = self._window
        document = window.document
        if document is None:
            return None
        source = document.path
        stem = (source or document.converted_from or Path("document")).stem
        directory = source.parent if source is not None else Path.home()
        suffix = f".{fmt}"
        while True:
            name, _ = QFileDialog.getSaveFileName(
                window,
                tr("export.title"),
                str(directory / (stem + suffix)),
                tr(f"export.filter.{fmt}"),
                options=QFileDialog.Option.DontUseNativeDialog,
            )
            if not name:
                return None
            path = Path(name)
            if path.suffix.lower() == suffix:
                return path
            path = path.with_name(path.name + suffix)
            if not path.exists() or window.editing.saving.confirm(
                tr("save.overwrite", name=path.name)
            ):
                return path

    def _start(self, fmt: ExportFormat, destination: Path) -> None:
        window = self._window
        document = window.document
        if document is None or self._guard is not None:
            return
        source = document.path or document.converted_from
        sheet_prefix = tr("export.page_label", n="{n}")
        guard = Guard(Event())
        model = window.pages.editing_overlay.model
        try:
            check_destination(destination, source)
            job = make_job(
                document,
                tuple(model.items()),
                model.images,
                fmt,
                sheet_prefix,
                guard=guard,
            )
        except (ExportError, SaveError) as error:
            self._finished(ExportOutcome(error_key=error.key))
        except MemoryError:
            self._finished(ExportOutcome(error_key="export.too_large"))
        except (
            Exception
        ) as error:  # PY-ERR-2: Report unexpected snapshot failures to the UI.
            log.exception(  # noqa: LOG007  # PY-LOG-3: Tracebacks may include sensitive document data.
                "Export snapshot failed (%s)", type(error).__name__, exc_info=False
            )
            self._finished(ExportOutcome(error_key="export.failed"))
        else:
            self._guard = guard
            self._target = ExportTarget(
                destination, fmt, sheet_prefix, document.was_encrypted, source
            )
            self._extract(job, guard, document.page_count)

    def _extract(self, job: ExportJob, guard: Guard, pages: int) -> None:
        dialog = QProgressDialog(
            tr("export.progress"), tr("export.cancel"), 0, pages, self._window
        )
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.setMinimumDuration(0)
        dialog.canceled.connect(guard.cancel.set)
        dialog.show()
        self._progress = dialog
        stepper = ExportStepper(job, guard, self)
        self._stepper = stepper
        stepper.progress.connect(self._update_progress)
        stepper.failed.connect(lambda key: self._finished(ExportOutcome(error_key=key)))
        stepper.cancelled.connect(lambda: self._finished(ExportOutcome(cancelled=True)))
        stepper.finished.connect(self._write)
        stepper.start()

    @Slot(int, int)
    def _update_progress(self, page: int, total: int) -> None:
        if self._progress is not None:
            self._progress.setMaximum(total)
            self._progress.setValue(page)

    @Slot(object)
    def _write(self, content: ExportContent) -> None:
        self._dispose_stepper()
        target, guard = self._target, self._guard
        if target is None or guard is None:
            return
        worker = ExportWriteWorker(content, target, guard)
        worker.signals.done.connect(self._finished, Qt.ConnectionType.QueuedConnection)
        self._pool.start(worker)

    @Slot(object)
    def _finished(self, outcome: ExportOutcome) -> None:
        self._clear()
        if self._closing:
            return
        window = self._window
        if outcome.cancelled:
            window.statusBar().showMessage(tr("export.cancelled"), 5000)
        elif outcome.error_key is not None:
            window._open_error(outcome.error_key)
        elif (result := outcome.result) is not None:
            window.statusBar().showMessage(tr("export.done"), 5000)
            if result.skipped_images or result.skipped_tables:
                QMessageBox.information(
                    window,
                    tr("export.title"),
                    tr(
                        "export.done_skipped",
                        images=result.skipped_images,
                        tables=result.skipped_tables,
                    ),
                )
        self.completed.emit(outcome)

    def _dispose_stepper(self) -> None:
        if self._stepper is not None:
            self._stepper.stop()
            self._stepper.deleteLater()
            self._stepper = None

    def _clear(self) -> None:
        self._dispose_stepper()
        if self._progress is not None:
            self._progress.hide()
            self._progress.deleteLater()
            self._progress = None
        self._guard = self._target = None

    def shutdown(self) -> None:
        """Cancel extraction and allow the writer a brief shutdown period."""
        self._closing = True
        if self._guard is not None:
            self._guard.cancel.set()
        self._clear()
        self._pool.waitForDone(3000)
