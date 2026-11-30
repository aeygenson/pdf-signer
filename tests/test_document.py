from pathlib import Path

import pymupdf
import pytest
from conftest import PdfFactory
from PySide6.QtGui import QFont, QPainter, QPdfWriter

from pdf_signer.core import document
from pdf_signer.core.document import PdfDocument, PdfOpenError
from pdf_signer.core.geometry import scale_for
from pdf_signer.core.platform import HostOs


def test_windows_open_keeps_path_and_releases_source_handle(
    pdf_factory: PdfFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(document, "current_os", lambda: HostOs.WINDOWS)
    source = pdf_factory()
    monkeypatch.setattr(document, "_WINDOWS_PDF_LIMIT", source.stat().st_size)
    opened = PdfDocument.open(source)
    try:
        assert opened.path == source
        assert opened._document.stream == source.read_bytes()
        pdf_factory("replacement.pdf", count=1).replace(source)
        assert opened.page_count == 5
        assert opened.search("Signing sample")
    finally:
        opened.close()


def test_windows_open_rejects_oversized_pdf(
    pdf_factory: PdfFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = pdf_factory()
    monkeypatch.setattr(document, "current_os", lambda: HostOs.WINDOWS)
    monkeypatch.setattr(
        document, "_WINDOWS_PDF_LIMIT", source.stat().st_size - 1, raising=False
    )
    with pytest.raises(PdfOpenError, match=r"error.pdf_too_large"):
        PdfDocument.open(source).close()


def test_geometry_and_coordinates(pdf_factory: PdfFactory) -> None:
    path = pdf_factory()
    document = PdfDocument.open(path)
    assert document.page_count == 5
    with pymupdf.open(path) as original:
        for i, expected in enumerate(((0, 0), (620, 0), (420, 620), (0, 420), (0, 0))):
            geometry = document.geometry(i)
            page = original[i]
            assert geometry.display_size == (page.rect.width, page.rect.height)
            assert geometry.to_display(0, 0) == expected
            point = (16.25, 21.5)
            assert geometry.to_canonical(*geometry.to_display(*point)) == point
            rect = (16.25, 21.5, 90.5, 100.25)
            assert geometry.rect_to_canonical(geometry.rect_to_display(rect)) == rect
    assert scale_for(1.5, 2) == 3
    document.close()


def test_search_on_rotated_and_cropped_pages(pdf_factory: PdfFactory) -> None:
    path = pdf_factory()
    document = PdfDocument.open(path)
    hits = document.search("sIGning")
    assert [hit.page for hit in hits] == [0, 1, 4]
    with pymupdf.open(path) as original:
        for hit in hits:
            page = original[hit.page]
            rect = pymupdf.Rect(hit.rects[0])
            assert page.rect.contains(rect * page.rotation_matrix)
            assert document.geometry(hit.page).rect_to_display(
                hit.rects[0]
            ) == pytest.approx(tuple(rect * page.rotation_matrix), abs=0.0001)
    assert document.search("absent") == []
    document.close()


@pytest.mark.usefixtures("qapp")
def test_search_ignores_cyrillic_case(tmp_path: Path) -> None:
    path = tmp_path / "cyrillic.pdf"
    writer = QPdfWriter(str(path))
    writer.setResolution(72)
    painter = QPainter(writer)
    painter.setFont(QFont("DejaVu Sans", 12))
    painter.drawText(60, 60, "Проверка")
    painter.drawText(60, 120, "ПРОВЕРКА")
    painter.end()
    document = PdfDocument.open(path)
    hits = document.search("проверка")
    assert len(hits) == 1
    assert len(hits[0].rects) == 2
    document.close()


@pytest.mark.parametrize("payload", [None, b"", b"not a PDF"])
def test_invalid_file(tmp_path: Path, payload: bytes | None) -> None:
    path = tmp_path / "invalid.pdf"
    if payload is not None:
        path.write_bytes(payload)
    with pytest.raises(PdfOpenError):
        PdfDocument.open(path)


@pytest.mark.parametrize("password", ["", "secret"])
def test_open_password_and_permissions(pdf_factory: PdfFactory, password: str) -> None:
    path = pdf_factory(
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="owner password",
        user_pw=password,
        permissions=0,
    )
    if password:
        with pytest.raises(PdfOpenError, match=r"error.password"):
            PdfDocument.open(path)
    else:
        document = PdfDocument.open(path)
        assert document.page_count == 5
        assert document.search("sample")
        document.close()
