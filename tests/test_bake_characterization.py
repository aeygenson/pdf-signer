import pymupdf
import pytest
from test_whiteout_verification import shared_form, whiteout

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.fonts import overlay_font_path
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.save import SaveError
from pdf_signer.core.whiteout import WhiteoutFallback


def _add_widget(page: pymupdf.Page, bounds: pymupdf.Rect) -> None:
    widget = pymupdf.Widget()
    widget.field_name = "Field"
    widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
    widget.rect = bounds
    page.add_widget(widget)


@pytest.mark.parametrize("edited", [False, True])
def test_raster_retry_refuses_widgets(*, edited: bool) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        _add_widget(page, pymupdf.Rect(40, 60, 90, 85))
        items = [OverlayItem(1, Kind.CHECK, 0, (40, 100, 60, 120))] if edited else []
        with pytest.raises(SaveError, match=r"save\.whiteout_form") as caught:
            bake(PdfDocument(pdf), items, raster_pages=frozenset({0}))
        assert type(caught.value) is SaveError


def test_fallback_refuses_widgets_on_affected_page() -> None:
    with shared_form() as pdf:
        _add_widget(pdf[1], pymupdf.Rect(40, 60, 90, 75))
        with pytest.raises(SaveError, match=r"save\.whiteout_form") as caught:
            bake(PdfDocument(pdf), [whiteout()])
    assert type(caught.value) is SaveError


def test_retained_text_cannot_request_a_second_raster_retry() -> None:
    with shared_form() as pdf:
        document = PdfDocument(pdf)
        with pytest.raises(WhiteoutFallback, match=r"save\.retained_content") as caught:
            bake(document, [whiteout()])
        assert caught.value.pages == {1}
        with pytest.raises(SaveError, match=r"save\.retained_content") as retry:
            bake(document, [whiteout()], raster_pages=frozenset({0}))
    assert type(retry.value) is SaveError


def test_raster_retry_rejects_annotation_retained_by_another_page() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=200, height=200)
        annotation = page.add_rect_annot((40, 85, 120, 105))
        xref = annotation.xref
        other = pdf.new_page(width=200, height=200)
        pdf.xref_set_key(other.xref, "Private", f"{xref} 0 R")
        with pytest.raises(SaveError, match=r"save\.retained_content") as caught:
            bake(PdfDocument(pdf), [whiteout()], raster_pages=frozenset({0}))
    assert type(caught.value) is SaveError


def test_missing_signature_is_a_save_failure() -> None:
    with pymupdf.open() as pdf:
        pdf.new_page()
        item = OverlayItem(1, Kind.SIGNATURE, 0, (40, 100, 60, 120), image="missing")
        with pytest.raises(SaveError, match=r"save\.failed") as caught:
            bake(PdfDocument(pdf), [item])
        assert caught.value.__cause__ is None


def test_pymupdf_failure_logs_only_type(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def fail(_document: PdfDocument) -> bytes:
        raise pymupdf.mupdf.FzErrorBase(1, "private filename")

    monkeypatch.setattr(PdfDocument, "export_bytes", fail)
    with pymupdf.open() as pdf:
        pdf.new_page()
        with pytest.raises(SaveError, match=r"save\.failed") as caught:
            bake(PdfDocument(pdf), [])
    assert isinstance(caught.value.__cause__, pymupdf.mupdf.FzErrorBase)
    assert caplog.messages == ["PDF bake failed (FzErrorBase)"]


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_bake_preserves_rotation_and_avoids_font_collision(rotation: int) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text(
            (40, 60), "Original", fontname="ovl", fontfile=str(overlay_font_path())
        )
        page.set_rotation(rotation)
        item = OverlayItem(1, Kind.TEXT, 0, (40, 100, 180, 125), text="Added")
        data = bake(PdfDocument(pdf), [item])
    with pymupdf.open("pdf", data) as saved:
        assert saved[0].rotation == rotation
        assert saved[0].get_text().splitlines() == ["Original", "Added"]
        assert {font[4] for font in saved[0].get_fonts()} == {"ovl", "ovlx"}
