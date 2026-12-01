from pathlib import Path
from threading import Event

import pymupdf
import pytest

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.export import ExportError, ExportFormat, Guard
from pdf_signer.core.export import preflight as resources
from pdf_signer.core.export.preflight import preflight
from pdf_signer.core.export.snapshot import make_job
from pdf_signer.core.export.writer import check_destination


@pytest.mark.parametrize("key", ["Width", "SMask"])
def test_oversized_image_never_constructs_pixmap(
    monkeypatch: pytest.MonkeyPatch, key: str
) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, (0, 0, 4, 4), False)  # noqa: FBT003  # PY-DEF-3: MuPDF alpha argument is positional.
        pixmap.clear_with(128)
        image = page.insert_image((0, 0, 40, 40), pixmap=pixmap)
        oversized = image
        if key == "SMask":
            oversized = pdf.get_new_xref()
            pdf.update_object(oversized, pdf.xref_object(image))
            pdf.update_stream(oversized, b"")
            pdf.xref_set_key(image, key, f"{oversized} 0 R")
        pdf.xref_set_key(oversized, "Width", "100000000")
        calls: list[tuple[object, ...]] = []
        monkeypatch.setattr(pymupdf, "Pixmap", lambda *args: calls.append(args))
        with pytest.raises(ExportError, match=r"export\.too_large"):
            preflight(pdf, Guard(Event()))
        assert not calls


def test_source_identity_cannot_be_the_destination(tmp_path: Path) -> None:
    source = tmp_path / "source.docx"
    source.write_bytes(b"PDF source")
    alias = tmp_path / "alias.docx"
    alias.hardlink_to(source)
    for target in (source, alias):
        with pytest.raises(ExportError, match=r"save\.same_file"):
            check_destination(target, source)
    assert source.read_bytes() == b"PDF source"


def test_preflight_rejects_large_page_count() -> None:
    with pymupdf.open() as pdf:
        for _ in range(501):
            pdf.new_page()
        with pytest.raises(ExportError, match=r"export\.too_many_pages"):
            preflight(pdf, Guard(Event()))


def test_inline_image_fails_before_rendering() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((30, 40), "BI inside a text string is just text")
        preflight(pdf, Guard(Event()))
        (contents,) = page.get_contents()
        pdf.update_stream(contents, b"BI /W 100000 /H 100000 /BPC 8 ID x EI")
        with pytest.raises(ExportError, match=r"export\.image_preflight"):
            preflight(pdf, Guard(Event()))


def test_decompressed_content_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(resources, "_MAX_CONTENT", 1024)
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((30, 40), "Visible text")
        (contents,) = page.get_contents()
        pdf.update_stream(contents, b" " * 2048)
        with pytest.raises(ExportError, match=r"export\.too_large"):
            preflight(pdf, Guard(Event()))


def test_source_preflight_runs_before_bake(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source = tmp_path / "image.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        pixmap = pymupdf.Pixmap(pymupdf.csGRAY, (0, 0, 2, 2), 0)
        pixmap.clear_with(32)
        image = page.insert_image((10, 10, 20, 20), pixmap=pixmap)
        pdf.xref_set_key(image, "Height", "100000000")
        pdf.save(source)
    document = PdfDocument.open(source)

    def unexpected_decode(*_args: object, **_kwargs: object) -> None:
        pytest.fail("Baking or pixel decoding ran before source preflight")

    monkeypatch.setattr("pdf_signer.core.export.snapshot.bake", unexpected_decode)
    monkeypatch.setattr(pymupdf, "Pixmap", unexpected_decode)
    try:
        with pytest.raises(ExportError, match=r"export\.too_large"):
            make_job(
                document, (), {}, ExportFormat.DOCX, "Page {n}", guard=Guard(Event())
            )
    finally:
        document.close()


def test_preflight_caps_image_resources() -> None:
    with pymupdf.open() as pdf:
        pdf.new_page()
        for _ in range(3000):
            xref = pdf.get_new_xref()
            pdf.update_object(
                xref,
                "<< /Subtype /Image /Width 1 /Height 1 "
                "/BitsPerComponent 8 /ColorSpace /DeviceGray >>",
            )
            pdf.update_stream(xref, b"\x00")
        with pytest.raises(ExportError, match=r"export\.too_large"):
            preflight(pdf, Guard(Event()))
