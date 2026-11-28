from pathlib import Path
from typing import NoReturn

import pymupdf
import pytest
from PIL import Image

from pdf_signer.library import scan_source


@pytest.mark.parametrize(
    "extension", ["heic", "heif", "avif", "png", "jpg", "tiff", "pdf"]
)
def test_oversized_scan_is_rejected_before_decoder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extension: str
) -> None:
    path = tmp_path / f"scan.{extension}"
    with path.open("wb") as stream:
        stream.truncate(64 * 1024 * 1024 + 1)

    def unexpected_decode(*_args: object, **_kwargs: object) -> NoReturn:
        pytest.fail("Oversized input reached a decoder")

    monkeypatch.setattr(Image, "open", unexpected_decode)
    monkeypatch.setattr(scan_source, "QImageReader", unexpected_decode)
    monkeypatch.setattr(pymupdf, "open", unexpected_decode)
    monkeypatch.setattr(
        scan_source,
        "_phone_formats",
        lambda: {
            "heic": "HEIF",
            "heif": "HEIF",
            "avif": "AVIF",
        },
    )

    with pytest.raises(scan_source.ScanError, match=r"^scan.too_large$"):
        scan_source.load_sheet(path)
    if extension == "pdf":
        with pytest.raises(scan_source.ScanError, match=r"^scan.too_large$"):
            scan_source.pdf_page_count(path)


def test_avif_stream_stays_bounded_if_file_grows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "scan.avif"
    path.touch()
    check_size = scan_source._check_input_size

    def grow_after_preflight(candidate: Path) -> None:
        check_size(candidate)
        with candidate.open("wb") as stream:
            stream.truncate(1025)

    def unexpected_decode(*_args: object, **_kwargs: object) -> NoReturn:
        pytest.fail("Oversized AVIF stream reached Pillow")

    monkeypatch.setattr(scan_source, "_INPUT_LIMIT", 1024)
    monkeypatch.setattr(scan_source, "_check_input_size", grow_after_preflight)
    monkeypatch.setattr(scan_source, "_phone_formats", lambda: {"avif": "AVIF"})
    monkeypatch.setattr(Image, "open", unexpected_decode)
    with pytest.raises(scan_source.ScanError, match=r"^scan.too_large$"):
        scan_source.load_sheet(path)
