"""Tester's extra checks: unrelated content must survive the bake, passwords must not leak."""

from pathlib import Path

import pymupdf
import pytest

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument, PdfPasswordError
from pdf_signer.core.overlay import Kind, OverlayItem, text_size
from pdf_signer.core.save import SaveError
from pdf_signer.core.whiteout import WhiteoutFallback


def make(path: Path, pages: int = 2) -> Path:
    with pymupdf.open() as pdf:
        for index in range(pages):
            page = pdf.new_page(width=500, height=700)
            page.insert_text(
                (50, 100), f"Times line {index}", fontname="tiro", fontsize=16
            )
            page.insert_text(
                (50, 140), f"Courier {index}", fontname="cour", fontsize=12
            )
            page.insert_text(
                (50, 180), "alpha beta gamma", fontname="helv", fontsize=14
            )
        pdf.set_toc([[1, "Chapter", 1]])
        pdf.set_metadata({"title": "Keep me"})
        page = pdf[pages - 1]
        page.insert_link(
            {
                "kind": pymupdf.LINK_GOTO,
                "from": pymupdf.Rect(50, 300, 150, 320),
                "page": 0,
                "to": pymupdf.Point(0, 0),
            }
        )
        page.add_highlight_annot(pymupdf.Rect(50, 85, 120, 105))
        pdf.save(path)
    return path


def test_unrelated_pages_fonts_links_annots_toc_survive(tmp_path: Path) -> None:
    path = make(tmp_path / "s.pdf")
    document = PdfDocument.open(path)
    items = [
        OverlayItem(
            1,
            Kind.TEXT,
            0,
            (
                100,
                400,
                100 + text_size("Hi Привет", 14)[0],
                400 + text_size("Hi", 14)[1],
            ),
            0,
            "Hi Привет",
        ),
        OverlayItem(2, Kind.WHITEOUT, 0, (45, 125, 200, 145)),
    ]
    data = bake(document, items)
    with pymupdf.open(path) as before, pymupdf.open("pdf", data) as after:
        assert after.page_count == 2
        assert after[1].get_text() == before[1].get_text()
        assert [f[3] for f in after[1].get_fonts()] == [
            f[3] for f in before[1].get_fonts()
        ]
        assert len(after[1].get_links()) == 1
        assert [a.type[0] for a in after[1].annots()] == [pymupdf.PDF_ANNOT_HIGHLIGHT]
        assert after.get_toc() == before.get_toc()
        assert after.metadata["title"] == "Keep me"
        text = after[0].get_text()
        assert "Courier" not in text
        assert "Times line 0" in text
        assert "alpha beta gamma" in text
        assert "Hi" in text
        assert "Привет" in text
    document.close()


def test_whiteout_partial_word_leaves_neighbours(tmp_path: Path) -> None:
    path = make(tmp_path / "s.pdf", 1)
    with pymupdf.open(path) as pdf:
        beta = pdf[0].search_for("beta")[0]
    document = PdfDocument.open(path)
    data = bake(document, [OverlayItem(1, Kind.WHITEOUT, 0, tuple(beta))])
    with pymupdf.open("pdf", data) as after:
        words = [w[4] for w in after[0].get_text("words")]
        assert "alpha" in words
        assert "gamma" in words
        assert "beta" not in words
        inset = (3, 1, -3, -1)
        pix = after[0].get_pixmap(
            clip=pymupdf.Rect(beta) + inset, colorspace=pymupdf.csGRAY
        )
        assert min(pix.samples) > 250
    document.close()


def test_restricted_encrypted_source_saves_unrestricted(tmp_path: Path) -> None:
    path = tmp_path / "r.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((50, 100), "secret text")
        pdf.save(
            path,
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            user_pw="userpw",
            owner_pw="ownerpw",
            permissions=pymupdf.PDF_PERM_ACCESSIBILITY,
        )
    with pytest.raises(PdfPasswordError) as info:
        PdfDocument.open(path)
    assert info.value.wrong is False
    with pytest.raises(PdfPasswordError) as info:
        PdfDocument.open(path, "")
    assert info.value.wrong is True
    document = PdfDocument.open(path, "userpw")
    data = bake(document, [OverlayItem(1, Kind.CHECK, 0, (100, 100, 118, 118))])
    document.close()
    assert b"userpw" not in data
    assert b"/Encrypt" not in data
    with pymupdf.open("pdf", data) as after:
        assert not after.needs_pass
        assert not after.is_encrypted
        assert after.permissions & pymupdf.PDF_PERM_PRINT
        assert after.permissions & pymupdf.PDF_PERM_MODIFY
        assert "secret text" in after[0].get_text()


def test_password_not_kept_on_document(tmp_path: Path) -> None:
    path = tmp_path / "r.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(
            path,
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            user_pw="uniquepw123",
            owner_pw="o",
        )
    document = PdfDocument.open(path, "uniquepw123")
    for value in vars(document).values():
        assert "uniquepw123" not in repr(value)
    document.close()


@pytest.mark.parametrize("keep_shared_page", [True, False])
def test_whiteout_does_not_export_original_shared_bitmap(
    *, keep_shared_page: bool
) -> None:
    with pymupdf.open() as source:
        page = source.new_page(width=100, height=100)
        page.draw_rect((0, 50, 100, 100), fill=(0, 0, 0), width=0)
        original = page.get_pixmap()
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=100, height=100)
        xref = page.insert_image(page.rect, pixmap=original)
        other = pdf.new_page(width=100, height=100)
        other.insert_image((0, 50, 100, 150), xref=xref)
        document = PdfDocument(pdf)
        if not keep_shared_page:
            document.delete(1)
        whiteout = OverlayItem(1, Kind.WHITEOUT, 0, (0, 48, 100, 100))
        try:
            data = bake(document, [whiteout])
        except SaveError as error:
            assert keep_shared_page
            assert error.key == "save.retained_image"  # noqa: PT017  # PY-DES-5: The test also permits direct success, so an exception is optional.
            assert isinstance(error, WhiteoutFallback)  # noqa: PT017  # PY-DES-5: The test also permits direct success, so an exception is optional.
            assert error.pages == {1}  # noqa: PT017  # PY-DES-5: The test also permits direct success, so an exception is optional.
            data = bake(document, [whiteout], raster_pages=frozenset(error.pages))
    with pymupdf.open("pdf", data) as saved:
        assert all(min(page.get_pixmap().samples) == 255 for page in saved)
        for xref in range(1, saved.xref_length()):
            if saved.xref_get_key(xref, "Subtype") == ("name", "/Image"):
                assert pymupdf.Pixmap(saved, xref).samples != original.samples
