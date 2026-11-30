"""Verify saved PDFs and replace their destinations atomically."""

from pathlib import Path

import pymupdf

from .document import PdfDocument, reopen_limit_exceeded
from .fsutil import atomic_write_bytes


class SaveError(Exception):
    """Report a save failure using a translation key."""

    def __init__(self, key: str) -> None:
        """Initialize the error with the message key shown by the UI."""
        super().__init__(key)
        self.key = key


def default_save_name(
    document: PdfDocument, suffix: str = "_signed", *, edited: bool = True
) -> Path:
    """Suggest an output path based on the source document."""
    if document.path is None:
        suggestion = document.suggested_path or Path.home() / "document.pdf"
        return (
            suggestion
            if suffix == "_signed" and (not edited or document.suggested_path is None)
            else suggestion.with_stem(suggestion.stem + suffix)
        )
    return document.path.with_name(f"{document.path.stem}{suffix}.pdf")


def verify_pdf(path: Path, expected_pages: int) -> None:
    """Check that the staged output is an unencrypted PDF of the expected size."""
    try:
        with pymupdf.open(path) as pdf:
            if (
                not pdf.is_pdf
                or pdf.needs_pass
                or pdf.is_encrypted
                or pdf.page_count != expected_pages
                or pdf.xref_get_key(-1, "Encrypt")[0] != "null"
            ):
                raise SaveError("save.verify")
    except (OSError, RuntimeError, ValueError, pymupdf.mupdf.FzErrorBase) as error:
        raise SaveError("save.verify") from error


def save_pdf(
    data: bytes,
    target: Path,
    *,
    source: Path | None,
    expected_pages: int,
    overwrite: bool,
    decrypted: bool = False,
) -> None:
    """Validate the destination and save the staged document."""
    if reopen_limit_exceeded(len(data)):
        raise SaveError("error.pdf_too_large")
    try:
        if (
            not overwrite
            and source is not None
            and (
                target.resolve() == source.resolve()
                or (target.exists() and source.exists() and target.samefile(source))
            )
        ):
            raise SaveError("save.same_file")
        atomic_write_bytes(
            target,
            data,
            mode=0o600 if decrypted else None,
            verify=lambda path: verify_pdf(path, expected_pages),
        )
    except (OSError, RuntimeError, ValueError) as error:
        raise SaveError("save.failed") from error
