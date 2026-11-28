"""Decode scans and render PDF pages as scan sources."""

from collections.abc import Iterator
from contextlib import contextmanager
from io import BytesIO
from math import ceil, floor
from pathlib import Path
from stat import S_ISREG
from typing import cast

import pymupdf
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.geometry import Rect

_PIXEL_LIMIT = 80_000_000
_DOCUMENT_SELECTION_LIMIT = 25_000_000
_INPUT_LIMIT = 64 * 1024 * 1024
_HEIF_EXTENSIONS = {"heic", "heif"}


def _phone_formats() -> dict[str, str]:
    try:
        import PIL.features  # noqa: PLC0415  # PY-IMP-5: Probe AVIF support on demand.
    except ImportError:
        return {}
    formats = {"avif": "AVIF"} if PIL.features.check("avif") else {}
    try:
        import pillow_heif  # noqa: PLC0415  # PY-IMP-5: Probe the optional HEIF codec on demand.
    except ImportError:
        return formats
    if callable(pillow_heif.register_heif_opener):
        formats.update(dict.fromkeys(_HEIF_EXTENSIONS, "HEIF"))
    return formats


def image_file_patterns() -> str:
    """Return the file filters for supported image formats."""
    formats = {
        bytes(fmt.data()).decode("ascii")
        for fmt in QImageReader.supportedImageFormats()
    } - {"pdf"}
    formats.difference_update(_HEIF_EXTENSIONS)
    formats.update(_phone_formats())
    return " ".join(f"*.{fmt}" for fmt in sorted(formats))


class ScanError(Exception):
    """Report a scan loading or rendering failure."""

    def __init__(self, key: str) -> None:
        """Record the translated error key."""
        self.key = key
        super().__init__(key)


def _check_input_size(path: Path) -> None:
    try:
        info = path.stat()
    except OSError:
        raise ScanError("scan.unreadable") from None
    if not S_ISREG(info.st_mode):
        raise ScanError("scan.unreadable")
    if info.st_size > _INPUT_LIMIT:
        raise ScanError("scan.too_large")


@contextmanager
def _pdf(path: Path) -> Iterator[pymupdf.Document]:
    _check_input_size(path)
    try:
        with pymupdf.open(path) as document:
            if not document.is_pdf or document.page_count < 1:
                raise ScanError("scan.bad_image")
            if document.needs_pass:
                raise ScanError("scan.pdf_protected")
            yield document
    except FileNotFoundError, pymupdf.FileNotFoundError, PermissionError:
        raise ScanError("scan.unreadable") from None
    except OSError, ValueError, RuntimeError, pymupdf.mupdf.FzErrorBase:
        raise ScanError("scan.bad_image") from None


def pdf_page_count(path: Path) -> int:
    """Return the number of pages available in the scan PDF."""
    with _pdf(path) as document:
        return cast(int, document.page_count)


def _pdf_sheet(path: Path, index: int) -> QImage:
    with _pdf(path) as document:
        if not 0 <= index < document.page_count:
            raise ScanError("scan.bad_image")
        page = document[index]
        scale = min(200 / 72, 5000 / max(page.rect.width, page.rect.height))
        pixmap = page.get_pixmap(
            matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB
        )
        return QImage(
            pixmap.samples,
            pixmap.width,
            pixmap.height,
            pixmap.stride,
            QImage.Format.Format_RGB888,
        ).convertToFormat(QImage.Format.Format_RGB32)


def load_sheet(path: Path, page: int = 0) -> QImage:
    """Load a PDF page or an image as an opaque scan."""
    extension = path.suffix.lower()[1:]
    if extension == "pdf":
        return _pdf_sheet(path, page)
    _check_input_size(path)
    if page != 0:
        raise ScanError("scan.bad_image")
    if extension in _HEIF_EXTENSIONS or extension == "avif":
        codec = _phone_formats().get(extension)
        if codec:
            return _opaque_sheet(_phone_sheet(path, codec))
    return _opaque_sheet(_qt_sheet(path))


class OpenDocumentSheet:
    """Render the authenticated document in display coordinates."""

    def __init__(self, document: PdfDocument) -> None:
        """Keep the authenticated PDF used for scan previews and selections."""
        self.document = document

    def _preview_scale(self, index: int) -> float:
        return min(200 / 72, 3000 / max(self.document.geometry(index).display_size))

    def _render(self, index: int, scale: float, *, clip: Rect | None = None) -> QImage:
        try:
            return _opaque_sheet(self.document.render(index, scale, clip=clip))
        except OSError, ValueError, RuntimeError, pymupdf.mupdf.FzErrorBase:
            raise ScanError("scan.bad_image") from None
        except MemoryError:
            raise ScanError("scan.too_large") from None

    def preview(self, index: int) -> QImage:
        """Render a page at the preview scale."""
        return self._render(index, self._preview_scale(index))

    def selection(self, index: int, rect: QRectF) -> tuple[QImage, QRectF]:
        """Render the selected region and return its local coordinates."""
        preview_scale = self._preview_scale(index)
        width, height = self.document.geometry(index).display_size
        region = QRectF(
            rect.x() / preview_scale,
            rect.y() / preview_scale,
            rect.width() / preview_scale,
            rect.height() / preview_scale,
        )
        region = region.intersected(QRectF(0, 0, width, height))
        if region.isEmpty():
            raise ScanError("scan.no_ink")
        scale = 300 / 72
        # Snap the clip origin to the render grid so the selection keeps its exact position.
        left, top = floor(region.left() * scale), floor(region.top() * scale)
        right, bottom = ceil(region.right() * scale), ceil(region.bottom() * scale)
        if (right - left) * (bottom - top) > _DOCUMENT_SELECTION_LIMIT:
            raise ScanError("scan.too_large")
        clip = (left / scale, top / scale, right / scale, bottom / scale)
        sheet = self._render(index, scale, clip=clip)
        return sheet, QRectF(
            region.x() * scale - left,
            region.y() * scale - top,
            region.width() * scale,
            region.height() * scale,
        )


def _phone_sheet(path: Path, codec: str) -> QImage:
    from PIL import (  # noqa: PLC0415  # PY-IMP-5: Load Pillow only for phone image decoding.
        Image,
        ImageOps,
    )

    if codec == "HEIF":
        import pillow_heif  # noqa: PLC0415  # PY-IMP-5: Import only for HEIF decoding.

        pillow_heif.register_heif_opener()
    try:
        # A filename lets libheif read lazily. Pillow's AVIF decoder reads
        # the entire stream, so give it a bounded snapshot.
        source: Path | BytesIO = path
        if codec == "AVIF":
            with path.open("rb") as stream:
                data = stream.read(_INPUT_LIMIT + 1)
            if len(data) > _INPUT_LIMIT:
                raise ScanError("scan.too_large")
            source = BytesIO(data)
        with Image.open(source, formats=[codec]) as image:
            if image.width * image.height > _PIXEL_LIMIT:
                raise ScanError("scan.too_large")
            # libheif applies container orientation. Pillow exposes AVIF orientation as EXIF.
            if codec == "AVIF":
                ImageOps.exif_transpose(image, in_place=True)
            rgba = image.convert("RGBA")
            return QImage(
                rgba.tobytes(),
                rgba.width,
                rgba.height,
                rgba.width * 4,
                QImage.Format.Format_RGBA8888,
            )
    except FileNotFoundError, PermissionError:
        raise ScanError("scan.unreadable") from None
    except Image.DecompressionBombError, MemoryError:
        raise ScanError("scan.too_large") from None
    except OSError, ValueError, RuntimeError, SyntaxError, EOFError:
        raise ScanError("scan.bad_image") from None


def _qt_sheet(path: Path) -> QImage:
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    # Let Qt use both the suffix and file contents. Some formats (e.g. TGA)
    # lack a reliable header signature.
    detected_format = reader.format().data()
    if detected_format == b"pdf":
        raise ScanError("scan.bad_image")
    size = reader.size()
    if reader.error() in (
        QImageReader.ImageReaderError.FileNotFoundError,
        QImageReader.ImageReaderError.DeviceError,
    ):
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
    return sheet


def _opaque_sheet(sheet: QImage) -> QImage:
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
