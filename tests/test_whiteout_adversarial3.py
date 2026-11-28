"""Extra probes: the covered text must not survive anywhere after a whiteout save."""

import pymupdf
import pytest

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.geometry import Rect
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.save import SaveError
from pdf_signer.core.whiteout import WhiteoutFallback

SECRET = "SENSITIVE"  # noqa: S105  # PY-SEC-4: Synthetic fixture text used exclusively by tests.


def _whiteout(page: int = 0, rect: Rect = (35, 80, 130, 110)) -> OverlayItem:
    return OverlayItem(1, Kind.WHITEOUT, page, rect)


def _everything(data: bytes) -> str:
    with pymupdf.open("pdf", data) as pdf:
        parts = [p.get_text() for p in pdf]
        parts += [pdf.xref_object(x) for x in range(1, pdf.xref_length())]
        parts += [
            (pdf.xref_stream(x) or b"").decode("latin-1")
            for x in range(1, pdf.xref_length())
            if pdf.xref_is_stream(x)
        ]
    return "\n".join(parts)


def _check(pdf: pymupdf.Document, items: list[OverlayItem]) -> None:
    try:
        try:
            data = bake(PdfDocument(pdf), items)
        except WhiteoutFallback as fallback:  # the documented page-image fallback
            data = bake(PdfDocument(pdf), items, raster_pages=frozenset(fallback.pages))
    except SaveError:
        return  # refusing is acceptable; leaking is not
    assert SECRET not in _everything(data)
    assert SECRET.encode() not in data
    with pymupdf.open("pdf", data) as saved:
        assert SECRET not in saved[0].get_text()


def _base(rotate: int = 0) -> tuple[pymupdf.Document, pymupdf.Page]:
    pdf = pymupdf.open()
    page = pdf.new_page(width=200, height=200)
    page.insert_text((40, 100), SECRET)
    page.set_rotation(rotate)
    return pdf, page


@pytest.mark.parametrize("rotate", [0, 90, 270])
def test_plain_whiteout_removes_text_on_rotated_pages(rotate: int) -> None:
    pdf, _ = _base(rotate)
    _check(pdf, [_whiteout()])


def test_outline_title_with_covered_text_is_not_leaked_or_save_refused() -> None:
    pdf, _ = _base()
    pdf.set_toc([[1, f"Chapter {SECRET}", 1]])
    _check(pdf, [_whiteout()])


def test_annotation_contents_on_whiteout_page() -> None:
    pdf, page = _base()
    annot = page.add_text_annot((150, 20), f"note {SECRET}")
    annot.update()
    _check(pdf, [_whiteout()])


def test_catalog_xmp_metadata_with_covered_text() -> None:
    pdf, _ = _base()
    xref = pdf.get_new_xref()
    pdf.update_object(xref, "<< /Type /Metadata /Subtype /XML >>")
    pdf.update_stream(xref, f"<x><dc:title>{SECRET}</dc:title></x>".encode())
    pdf.xref_set_key(pdf.pdf_catalog(), "Metadata", f"{xref} 0 R")
    _check(pdf, [_whiteout()])


def test_document_info_with_covered_text() -> None:
    pdf, _ = _base()
    pdf.set_metadata({"title": SECRET, "subject": f"re {SECRET}"})
    _check(pdf, [_whiteout()])


def test_text_in_second_page_whiteout_and_unrelated_first_page_kept() -> None:
    pdf = pymupdf.open()
    keep = pdf.new_page(width=200, height=200)
    keep.insert_text((40, 100), "KEEPME")
    other = pdf.new_page(width=200, height=200)
    other.insert_text((40, 100), SECRET)
    data = bake(PdfDocument(pdf), [_whiteout(page=1)])
    with pymupdf.open("pdf", data) as saved:
        assert "KEEPME" in saved[0].get_text()
        assert SECRET not in saved[1].get_text()
    assert SECRET.encode() not in data
