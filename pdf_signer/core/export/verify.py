"""Check the staged export before atomic replacement."""

from pathlib import Path
from zipfile import ZIP_STORED, BadZipFile, ZipFile

from .model import ExportFormat
from .write_odf import ODF_MIME


class ExportError(Exception):
    """Report an export failure using a translation key."""

    def __init__(self, key: str) -> None:
        """Store the message key for the UI."""
        super().__init__(key)
        self.key = key


def _valid_parts(package: ZipFile, fmt: ExportFormat) -> bool:
    names = package.namelist()
    if fmt is ExportFormat.DOCX:
        return "word/document.xml" in names
    if fmt is ExportFormat.XLSX:
        return "xl/workbook.xml" in names
    kind = "text" if fmt is ExportFormat.ODT else "spreadsheet"
    return (
        names[:1] == ["mimetype"]
        and "content.xml" in names
        and package.getinfo("mimetype").compress_type == ZIP_STORED
        and package.read("mimetype") == f"{ODF_MIME}.{kind}".encode()
    )


def verify_package(path: Path, fmt: ExportFormat) -> None:
    """Require intact ZIP members and the format's main document part."""
    try:
        with ZipFile(path) as package:
            valid = _valid_parts(package, fmt) and package.testzip() is None
    except (BadZipFile, RuntimeError, NotImplementedError) as error:
        raise ExportError("export.failed") from error
    if not valid:
        raise ExportError("export.failed")
