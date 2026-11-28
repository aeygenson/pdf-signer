from contextlib import contextmanager
from pathlib import Path

import pymupdf
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QImageReader, QPainter

_PIXEL_LIMIT = 80_000_000


def image_file_patterns() -> str:
    formats = sorted({bytes(fmt).decode("ascii") for fmt in QImageReader.supportedImageFormats()} - {"pdf"})
    return " ".join(f"*.{fmt}" for fmt in formats)


class ScanError(Exception):
    def __init__(self, key: str) -> None:
        self.key = key
        super().__init__(key)


@contextmanager
def _pdf(path: Path):
    try:
        with pymupdf.open(path) as document:
            if not document.is_pdf or document.page_count < 1:
                raise ScanError("scan.bad_image")
            if document.needs_pass:
                raise ScanError("scan.pdf_protected")
            yield document
    except (FileNotFoundError, pymupdf.FileNotFoundError, PermissionError):
        raise ScanError("scan.unreadable") from None
    except (OSError, ValueError, RuntimeError, pymupdf.mupdf.FzErrorBase):
        raise ScanError("scan.bad_image") from None


def pdf_page_count(path: Path) -> int:
    with _pdf(path) as document:
        return document.page_count


def _pdf_sheet(path: Path, index: int) -> QImage:
    with _pdf(path) as document:
        if not 0 <= index < document.page_count:
            raise ScanError("scan.bad_image")
        page = document[index]
        scale = min(200 / 72, 5000 / max(page.rect.width, page.rect.height))
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB)
        return QImage(pixmap.samples, pixmap.width, pixmap.height, pixmap.stride,
                      QImage.Format.Format_RGB888).convertToFormat(QImage.Format.Format_RGB32)


def load_sheet(path: Path, page: int = 0) -> QImage:
    if path.suffix.lower() == ".pdf":
        return _pdf_sheet(path, page)
    if page != 0:
        raise ScanError("scan.bad_image")
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    # Let Qt use both the suffix and file contents. Some formats (e.g. TGA)
    # lack a reliable header signature.
    detected_format = bytes(reader.format())
    if detected_format == b"pdf":
        raise ScanError("scan.bad_image")
    size = reader.size()
    if reader.error() in (QImageReader.ImageReaderError.FileNotFoundError,
                          QImageReader.ImageReaderError.DeviceError):
        raise ScanError("scan.unreadable")
    if not size.isValid():
        raise ScanError("scan.bad_image")
    if size.width() * size.height() > _PIXEL_LIMIT:
        raise ScanError("scan.too_large")
    limit = QImageReader.allocationLimit()
    # Qt estimates image allocations at a minimum of four bytes per pixel.
    if 0 < limit < 320:
        QImageReader.setAllocationLimit(320)
    try:
        sheet = reader.read()
    finally:
        if 0 < limit < 320:
            QImageReader.setAllocationLimit(limit)
    if sheet.isNull():
        raise ScanError("scan.bad_image")
    if not sheet.hasAlphaChannel():
        return sheet.convertToFormat(QImage.Format.Format_RGB32)
    flattened = QImage(sheet.size(), QImage.Format.Format_RGB32)
    if flattened.isNull():
        raise ScanError("scan.too_large")
    flattened.fill(Qt.GlobalColor.white)
    painter = QPainter(flattened)
    painter.drawImage(0, 0, sheet)
    painter.end()
    return flattened
