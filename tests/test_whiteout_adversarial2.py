from collections.abc import Iterable
from pathlib import Path

import pymupdf
import pytest

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.fonts import overlay_font_path
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.whiteout import WhiteoutFallback

CYR = "Секретное слово"


def _all_text(data: bytes) -> str:
    out = []
    with pymupdf.open("pdf", data) as d:
        out += [p.get_text() for p in d]
        for x in range(1, d.xref_length()):
            s = d.xref_stream(x) or b""
            out.append(s.decode("latin-1"))
    return "\n".join(out)


def _bake_with_fallback(document: PdfDocument, items: Iterable[OverlayItem]) -> bytes:
    try:
        return bake(document, items)
    except WhiteoutFallback as e:
        return bake(document, items, raster_pages=frozenset(e.pages))


@pytest.mark.parametrize("rotation", [0, 90, 270])
def test_cyrillic_whiteout_rotated_page(rotation: int) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=300, height=300)
        page.insert_text(
            (40, 100), CYR, fontname="cv", fontfile=str(overlay_font_path())
        )
        page.set_rotation(rotation)
        document = PdfDocument(pymupdf.open("pdf", pdf.tobytes()))
    rect = pymupdf.Rect(30, 80, 200, 110)
    item = OverlayItem(1, Kind.WHITEOUT, 0, (rect.x0, rect.y0, rect.x1, rect.y1))
    data = _bake_with_fallback(document, [item])
    assert CYR not in _all_text(data)
    with pymupdf.open("pdf", data) as saved:
        assert saved[0].rotation == rotation
        assert saved[0].get_text().strip() == ""


def test_partial_overlap_removes_whole_word_only_when_covered() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=300, height=300)
        page.insert_text((40, 100), "Alpha")
        page.insert_text((40, 200), "Bravo")
        document = PdfDocument(pymupdf.open("pdf", pdf.tobytes()))
    item = OverlayItem(1, Kind.WHITEOUT, 0, (30, 85, 120, 110))
    data = _bake_with_fallback(document, [item])
    with pymupdf.open("pdf", data) as saved:
        t = saved[0].get_text()
        assert "Alpha" not in t
        assert "Bravo" in t


def test_encrypted_source_with_clipped_form_fallback_saves_plain(
    tmp_path: Path,
) -> None:
    with pymupdf.open() as form:
        form.new_page(width=200, height=200).insert_text((40, 100), "Sample word")
        pdf = pymupdf.open()
        for clip in (None, pymupdf.Rect(0, 0, 200, 40)):
            p = pdf.new_page(width=200, height=200)
            p.show_pdf_page(p.rect, form, 0, clip=clip)
    path = tmp_path / "e.pdf"
    pdf.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="u", owner_pw="o")
    doc = pymupdf.open(path)
    assert doc.authenticate("u")
    document = PdfDocument(doc)
    item = OverlayItem(1, Kind.WHITEOUT, 0, (35, 80, 130, 110))
    data = _bake_with_fallback(document, [item])
    with pymupdf.open("pdf", data) as saved:
        assert not saved.needs_pass
        assert not saved.is_encrypted
    assert "Sample word" not in _all_text(data)
