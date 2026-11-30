"""Run share discovery and launch work away from the Qt GUI thread."""

import logging
from functools import partial
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal

from pdf_signer.core.share import ShareResult, ShareService
from pdf_signer.core.share.saved_file import SavedFile

_log = logging.getLogger(__name__)


class ShareSignals(QObject):
    """Deliver share outcomes to the GUI thread."""

    targets_ready = Signal(list)
    share_done = Signal(object)


class ShareWorker(QRunnable):
    """Perform one share operation on the thread pool."""

    def __init__(self, service: ShareService, path: Path | None = None) -> None:
        """Prepare a discovery job."""
        super().__init__()
        self.signals = ShareSignals()
        self._service = service
        self._operation = partial(self._discover, path)

    @classmethod
    def share(
        cls,
        service: ShareService,
        target_id: str,
        path: Path,
        choice: str | None,
        saved_file: SavedFile,
    ) -> ShareWorker:
        """Prepare a job to share a saved file."""
        worker = cls(service)
        worker._operation = partial(worker._share, target_id, path, choice, saved_file)
        return worker

    def run(self) -> None:
        """Run the prepared operation on a pool thread."""
        self._operation()

    def _discover(self, path: Path | None) -> None:
        try:
            targets = self._service.targets(refresh=True, path=path)
        except Exception:  # noqa: BLE001  # PY-ERR-2: Recover at the worker boundary.
            _log.exception("Share discovery failed", exc_info=False)
            targets = []
        self.signals.targets_ready.emit(targets)

    def _share(
        self, target_id: str, path: Path, choice: str | None, saved_file: SavedFile
    ) -> None:
        try:
            result = self._service.share(target_id, path, choice, saved_file=saved_file)
        except Exception:  # noqa: BLE001  # PY-ERR-2: Recover at the worker boundary.
            _log.exception("Share worker failed", exc_info=False)
            result = ShareResult(ok=False, error_key="share.error.failed")
        self.signals.share_done.emit(result)
