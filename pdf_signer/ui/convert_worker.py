"""Run office document conversion on a Qt pool thread."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QRunnable, Signal

from pdf_signer.core.convert import ConvertCancelled, ConvertError

type Conversion = Callable[[Path, Event], bytes]
log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ConvertOutcome:
    """Carry converted bytes or a translated error back to the GUI thread."""

    data: bytes | None = None
    error_key: str | None = None
    cancelled: bool = False


class ConvertSignals(QObject):
    """Deliver the result to the GUI thread."""

    done = Signal(object)


class ConvertWorker(QRunnable):
    """Perform one conversion with no access to window state."""

    def __init__(self, source: Path, cancel: Event, convert: Conversion) -> None:
        """Keep the job arguments for the pool thread."""
        super().__init__()
        self.signals = ConvertSignals()
        self._source = source
        self._cancel = cancel
        self._convert = convert

    def run(self) -> None:
        """Convert the source and emit one terminal outcome."""
        try:
            data = self._convert(self._source, self._cancel)
        except ConvertCancelled:
            outcome = ConvertOutcome(cancelled=True)
        except ConvertError as error:
            outcome = ConvertOutcome(error_key=error.key)
        except (
            Exception
        ):  # PY-ERR-2: Translate unexpected failures at the worker boundary.
            log.exception(  # noqa: LOG007  # PY-LOG-3: Tracebacks can expose source paths.
                "Conversion of %s finished: failed",
                self._source.suffix.lower(),
                exc_info=False,
            )
            outcome = ConvertOutcome(error_key="convert.failed")
        else:
            outcome = ConvertOutcome(data=data)
        self.signals.done.emit(outcome)
