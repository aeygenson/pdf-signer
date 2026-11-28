import struct
import zlib
from pathlib import Path
from typing import cast

import pymupdf
import pytest
from conftest import PdfFactory
from PySide6.QtGui import QColor, QImage

from pdf_signer.library.scan_source import ScanError, load_sheet, pdf_page_count


@pytest.mark.parametrize("extension", ["png", "jpg", "tiff", "bmp", "webp"])
def test_load_images(tmp_path: Path, extension: str) -> None:
    path = tmp_path / f"sheet.{extension}"
    image = QImage(80, 60, QImage.Format.Format_RGB32)
    image.fill(QColor(220, 210, 205))
    assert image.save(str(path))
    loaded = load_sheet(path)
    assert loaded.size() == image.size()
    assert not loaded.hasAlphaChannel()
    got = loaded.pixelColor(10, 10)
    channels = cast(tuple[int, int, int, int], got.getRgb())
    assert all(
        abs(x - y) <= 2 for x, y in zip(channels, (220, 210, 205, 255), strict=False)
    )


def test_load_gif(tmp_path: Path) -> None:
    path = tmp_path / "sheet.gif"
    # A one-pixel GIF with a black first frame.
    path.write_bytes(
        bytes.fromhex(
            "47494638396101000100800000000000ffffff2c00000000010001000002024401003b"
        )
    )
    assert load_sheet(path).pixelColor(0, 0) == QColor("black")


def test_transparency_and_exif(tmp_path: Path) -> None:
    image = QImage(80, 60, QImage.Format.Format_RGBA8888)
    image.fill(QColor(0, 0, 0, 0))
    png, jpg = tmp_path / "sheet.png", tmp_path / "sheet.jpg"
    assert image.save(str(png))
    assert load_sheet(png).pixelColor(10, 10) == QColor("white")
    assert image.save(str(jpg))
    data = jpg.read_bytes()
    exif = b"Exif\0\0" + struct.pack("<2sHIHHHIII", b"II", 42, 8, 1, 0x112, 3, 1, 6, 0)
    jpg.write_bytes(
        data[:2] + b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif + data[2:]
    )
    transformed = load_sheet(jpg)
    assert (transformed.width(), transformed.height()) == (60, 80)


def test_load_pdf_and_errors(tmp_path: Path, pdf_factory: PdfFactory) -> None:
    path = pdf_factory(count=2)
    assert pdf_page_count(path) == 2
    first, second = load_sheet(path), load_sheet(path, 1)
    assert first.width() == second.height()
    assert first.height() == second.width()
    with pytest.raises(ScanError, match="bad_image"):
        load_sheet(path, 2)
    protected = pdf_factory(
        name="protected.pdf",
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw="password",
        owner_pw="owner",
    )
    with pytest.raises(ScanError, match="pdf_protected"):
        load_sheet(protected)
    bad = tmp_path / "bad.png"
    with pytest.raises(ScanError, match="unreadable"):
        load_sheet(bad)
    bad.write_text("not a PNG")
    with pytest.raises(ScanError, match="bad_image"):
        load_sheet(bad)
    header = b"IHDR" + struct.pack(">IIBBBBB", 9000, 9000, 8, 2, 0, 0, 0)
    bad.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + header
        + struct.pack(">I", zlib.crc32(header))
        + b"\x00\x00\x00\x00IDAT"
    )
    with pytest.raises(ScanError, match="too_large"):
        load_sheet(bad)
