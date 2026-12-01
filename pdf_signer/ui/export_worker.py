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


@dataclass(frozen=True, slots=True)
class ExportTarget:
    """Describe the chosen format, path, and source protections."""

    path: Path
    fmt: ExportFormat
    sheet_prefix: str
    private: bool
    source: Path | None = None


class ExportWriteWorker(QRunnable):
    """Build and write output using only immutable extracted content."""

    def __init__(
        self,
        content: ExportContent,
        target: ExportTarget,
        guard: Guard,
    ) -> None:
        """Keep the inputs and the shared cancellation and deadline guard."""
        super().__init__()
        self.signals = ExportSignals()
        self._content = content
        self._target = target
        self._guard = guard

    def run(self) -> None:
        """Serialize, commit atomically, and report one outcome."""
        try:
            target = self._target
            result = build_export(
                self._content, target.fmt, target.sheet_prefix, self._guard
            )
            self._guard.check()
            write_export(
                result,
                target.fmt,
                target.path,
                private=target.private,
                source=target.source,
            )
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
