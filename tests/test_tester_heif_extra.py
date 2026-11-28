from contextlib import suppress
from pathlib import Path

import pytest
from PIL import Image
from pillow_heif import from_pillow

from pdf_signer.library.scan_source import ScanError, load_sheet


def test_truncated_heic_is_clean_error(tmp_path: Path) -> None:
    p = tmp_path / "a.heic"
    from_pillow(Image.new("RGB", (64, 64), "white")).save(p)
    data = p.read_bytes()
    p.write_bytes(data[: len(data) // 2])
    with pytest.raises(ScanError):
        load_sheet(p)


def test_truncated_avif_is_clean_error(tmp_path: Path) -> None:
    p = tmp_path / "a.avif"
    Image.new("RGB", (64, 64), "white").save(p)
    p.write_bytes(p.read_bytes()[:40])
    with pytest.raises(ScanError):
        load_sheet(p)


def test_heic_with_alpha_flattened_on_white(tmp_path: Path) -> None:
    p = tmp_path / "a.heic"
    from_pillow(Image.new("RGBA", (32, 32), (0, 0, 0, 0))).save(p)
    s = load_sheet(p)
    assert not s.hasAlphaChannel()
    assert s.pixelColor(5, 5).red() > 240


def test_png_named_heic_is_clean_error_or_loads(tmp_path: Path) -> None:
    p = tmp_path / "a.heic"
    Image.new("RGB", (8, 8), "white").save(p, format="PNG")
    with suppress(ScanError):
        load_sheet(p)


def test_missing_avif(tmp_path: Path) -> None:
    with pytest.raises(ScanError, match="unreadable"):
        load_sheet(tmp_path / "x.avif")
