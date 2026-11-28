from contextlib import contextmanager
from pathlib import Path

import pymupdf
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QImageReader, QPainter

_PIXEL_LIMIT = 80_000_000
_HEIF_EXTENSIONS = {"heic", "heif"}


def _phone_formats() -> dict[str, str]:
    try:
        from PIL import features
    except ImportError:
        return {}
    formats = {"avif": "AVIF"} if features.check("avif") else {}
    try:
        import pillow_heif
    except ImportError:
        return formats
    if callable(pillow_heif.register_heif_opener):
        formats.update(dict.fromkeys(_HEIF_EXTENSIONS, "HEIF"))
    return formats


def image_file_patterns() -> str:
    formats = {bytes(fmt).decode("ascii") for fmt in QImageReader.supportedImageFormats()} - {"pdf"}
    formats.difference_update(_HEIF_EXTENSIONS)
    formats.update(_phone_formats())
    return " ".join(f"*.{fmt}" for fmt in sorted(formats))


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
    extension = path.suffix.lower()[1:]
    if extension == "pdf":
        return _pdf_sheet(path, page)
    if page != 0:
        raise ScanError("scan.bad_image")
    if extension in _HEIF_EXTENSIONS or extension == "avif":
        codec = _phone_formats().get(extension)
        if codec:
            return _opaque_sheet(_phone_sheet(path, codec))
    return _opaque_sheet(_qt_sheet(path))


def _phone_sheet(path: Path, codec: str) -> QImage:
    from PIL import Image, ImageOps

    if codec == "HEIF":
        from pillow_heif import register_heif_opener

        register_heif_opener()
    try:
        source = path.open("rb")
    except OSError:
        raise ScanError("scan.unreadable") from None
    try:
        with source, Image.open(source, formats=[codec]) as image:
            if image.width * image.height > _PIXEL_LIMIT:
                raise ScanError("scan.too_large")
            # libheif applies container orientation. Pillow exposes AVIF orientation as EXIF.
            if codec == "AVIF":
                ImageOps.exif_transpose(image, in_place=True)
            rgba = image.convert("RGBA")
            return QImage(rgba.tobytes(), rgba.width, rgba.height, rgba.width * 4,
                          QImage.Format.Format_RGBA8888)
    except (Image.DecompressionBombError, MemoryError):
        raise ScanError("scan.too_large") from None
    except (OSError, ValueError, RuntimeError, SyntaxError, EOFError):
        raise ScanError("scan.bad_image") from None


def _qt_sheet(path: Path) -> QImage:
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
