"""Share cancellation and deadline checks across the export phases."""

from threading import Event
from time import monotonic
from typing import Final

from .verify import ExportError

MAX_OUTPUT_BYTES: Final = 256 * 1024 * 1024
MAX_PDF_BYTES: Final = 200 * 1024 * 1024
MAX_IMAGE_BYTES: Final = 150 * 1024 * 1024
MAX_IMAGES: Final = 2000
MAX_PAGES: Final = 500
TIMEOUT_SECONDS: Final = 60


class ExportCancelled(Exception):  # noqa: N818  # PY-NAME-3: Match the approved cancellation interface.
    """Signal that the user cancelled the export."""


class Guard:
    """Check the job's shared cancellation event and monotonic deadline."""

    def __init__(self, cancel: Event) -> None:
        """Start the export deadline."""
        self.cancel = cancel
        self.deadline = monotonic() + TIMEOUT_SECONDS

    def check(self) -> None:
        """Raise if cancelled or if the export ran out of time."""
        if self.cancel.is_set():
            raise ExportCancelled
        if monotonic() >= self.deadline:
            raise ExportError("export.timeout")
