"""Define shared office conversion contracts."""

from pathlib import Path
from threading import Event
from typing import Final, Protocol

CONVERTIBLE_SUFFIXES: Final = frozenset({".docx", ".doc", ".odt", ".rtf"})


class ConvertError(Exception):
    """Report a conversion failure using a translation key."""

    def __init__(self, key: str) -> None:
        """Record the message key shown by the UI."""
        super().__init__(key)
        self.key = key


class ConvertCancelled(Exception):  # noqa: N818  # PY-NAME-3: Approved cancellation interface.
    """Signal that the caller cancelled conversion."""


class ConverterUnavailable(ConvertError):  # noqa: N818  # PY-NAME-3: Approved converter interface.
    """Signal that another compatible converter may handle the document."""

    def __init__(self) -> None:
        """Record the translation key for an unavailable converter."""
        super().__init__("convert.unavailable")


class OfficeConverter(Protocol):
    """Export an office document from a private workspace."""

    @property
    def name(self) -> str:
        """Return the converter name."""

    @property
    def suffixes(self) -> frozenset[str]:
        """Return the supported filename suffixes."""

    def convert(
        self, src: Path, outdir: Path, cancel: Event | None, *, timeout: float
    ) -> None:
        """Write outdir/<src.stem>.pdf from the private source copy."""
