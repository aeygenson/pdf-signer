import sys
from pathlib import Path

import pytest
from PIL import Image, features
from pillow_heif import from_pillow, libheif_info
from PySide6.QtGui import QColor

from pdf_signer.library.scan_source import ScanError, image_file_patterns, load_sheet


def save_heif(image: Image.Image, path: Path, **kwargs: object) -> None:
    if not libheif_info()["HEIF"]:
        pytest.skip(
            "The installed pillow-heif build has no HEVC encoder for the test fixture"
        )
    from_pillow(image).save(path, **kwargs)


@pytest.mark.parametrize("extension", ["HEIC", "heif", "avif"])
def test_import_phone_photo(tmp_path: Path, extension: str) -> None:
    path = tmp_path / f"sheet.{extension}"
    image = Image.new("RGB", (80, 60), "white")
    image.paste((0, 20, 90), (0, 0, 30, 25))
    exif = image.getexif()
    exif[274] = 6
    if extension == "avif":
        if not features.check("avif"):
            pytest.skip(
                "The installed Pillow build has no AVIF codec for the test fixture"
            )
        image.save(path, exif=exif)
        expected_size, ink_position = (60, 80), (50, 10)
    else:
        # libheif stores a container rotation and swaps coded dimensions on encode.
        save_heif(image, path, exif=exif.tobytes())
        assert b"irot" in path.read_bytes()
        expected_size, ink_position = (80, 60), (65, 45)

    assert f"*.{extension.lower()}" in image_file_patterns().split()
    sheet = load_sheet(path)
    assert (sheet.width(), sheet.height()) == expected_size
    assert not sheet.hasAlphaChannel()
    assert sheet.pixelColor(10, 10).red() > 240
    ink = sheet.pixelColor(*ink_position)
    assert ink.red() < 20
    assert ink.blue() > 60


def test_heif_errors(tmp_path: Path) -> None:
    path = tmp_path / "sheet.heic"
    with pytest.raises(ScanError, match="unreadable"):
        load_sheet(path)
    path.write_bytes(b"invalid")
    with pytest.raises(ScanError, match="bad_image"):
        load_sheet(path)


def test_heif_size_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "sheet.heic"
    save_heif(Image.new("RGB", (80, 60)), path)
    monkeypatch.setattr("pdf_signer.library.scan_source._PIXEL_LIMIT", 4799)
    with pytest.raises(ScanError, match="too_large"):
        load_sheet(path)


def test_scan_import_without_optional_codec(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "pillow_heif", None)
    assert {"*.heic", "*.heif"}.isdisjoint(image_file_patterns().split())
    path = tmp_path / "sheet.png"
    Image.new("RGB", (10, 10), "white").save(path)
    assert load_sheet(path).pixelColor(0, 0) == QColor("white")
