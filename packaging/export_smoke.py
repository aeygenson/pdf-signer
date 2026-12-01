"""Exercise the frozen export stepper and writer with the CI fixture."""

from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, Qt, QThreadPool, Slot
from PySide6.QtWidgets import QApplication

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.export import ExportContent, ExportFormat, Guard
from pdf_signer.core.export.snapshot import make_job
from pdf_signer.ui.export_stepper import ExportStepper
from pdf_signer.ui.export_worker import ExportOutcome, ExportTarget, ExportWriteWorker


class _Smoke(QObject):
    def __init__(self, app: QApplication, source: Path, output: Path) -> None:
        super().__init__(app)
        self.app = app
        self.source = source
        self.output = output
        self.pool = QThreadPool(self)
        self.formats = iter((ExportFormat.DOCX, ExportFormat.XLSX))
        self.stepper: ExportStepper | None = None

    def start(self) -> None:
        fmt = next(self.formats, None)
        if fmt is None:
            self.app.exit(0)
            return
        guard = Guard(Event())
        document = PdfDocument.open(self.source)
        try:
            job = make_job(document, (), {}, fmt, "Page {n}", guard=guard)
        finally:
            document.close()
        target = ExportTarget(
            self.output / f"smoke.{fmt}",
            fmt,
            job.sheet_prefix,
            private=False,
            source=self.source,
        )
        stepper = ExportStepper(job, guard, self)
        self.stepper = stepper
        stepper.finished.connect(lambda content: self._write(content, target, guard))
        stepper.failed.connect(lambda _key: self.app.exit(1))
        stepper.cancelled.connect(lambda: self.app.exit(1))
        stepper.start()

    def _write(
        self, content: ExportContent, target: ExportTarget, guard: Guard
    ) -> None:
        worker = ExportWriteWorker(content, target, guard)
        worker.signals.done.connect(self._done, Qt.ConnectionType.QueuedConnection)
        self.pool.start(worker)

    @Slot(object)
    def _done(self, outcome: ExportOutcome) -> None:
        if self.stepper is not None:
            self.stepper.deleteLater()
            self.stepper = None
        if outcome.result is None:
            self.app.exit(1)
        else:
            self.start()


def run(source: Path, output: Path) -> int:
    """Export the smoke PDF and return a failing exit code on error."""
    app = QApplication([])
    smoke = _Smoke(app, source, output)
    smoke.start()
    return app.exec()
