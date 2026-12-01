"""Write a completed PDF export on a Qt pool thread."""

import logging
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal

from pdf_signer.core.export import (
    ExportCancelled,
    ExportContent,
    ExportError,
    ExportFormat,
    ExportResult,
    Guard,
    build_export,
    write_export,
)

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ExportOutcome:
    """Carry the result or a translated failure back to the GUI thread."""

    result: ExportResult | None = None
    error_key: str | None = None
    cancelled: bool = False


class ExportSignals(QObject):
    """Deliver the terminal outcome to the GUI thread."""

    done = Signal(object)


class ExportWriteWorker(QRunnable):
    """Build and write output using only immutable extracted content."""

    def __init__(
        self,
        content: ExportContent,
        fmt: ExportFormat,
        sheet_prefix: str,
        target: Path,
        guard: Guard,
        *,
        private: bool,
    ) -> None:
        """Keep the inputs and the shared cancellation and deadline guard."""
        super().__init__()
        self.signals = ExportSignals()
        self._content = content
        self._fmt = fmt
        self._sheet_prefix = sheet_prefix
        self._target = target
        self._guard = guard
        self._private = private

    def run(self) -> None:
        """Serialize, commit atomically, and report one outcome."""
        try:
            result = build_export(
                self._content, self._fmt, self._sheet_prefix, self._guard
            )
            self._guard.check()
            write_export(result, self._fmt, self._target, private=self._private)
        except ExportCancelled:
            outcome = ExportOutcome(cancelled=True)
        except ExportError as error:
            outcome = ExportOutcome(error_key=error.key)
        except MemoryError:
            outcome = ExportOutcome(error_key="export.too_large")
        except (
            Exception
        ) as error:  # PY-ERR-2: Report unexpected failures at the worker boundary.
            log.exception(  # noqa: LOG007  # PY-LOG-3: Tracebacks can expose document data.
                "Export writer failed (%s)", type(error).__name__, exc_info=False
            )
            outcome = ExportOutcome(error_key="export.failed")
        else:
            outcome = ExportOutcome(result=result)
        self.signals.done.emit(outcome)
