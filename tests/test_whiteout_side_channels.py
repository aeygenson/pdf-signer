import gzip

import pymupdf
import pytest

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.save import SaveError
from pdf_signer.core.whiteout import WhiteoutFallback

SECRET = "SENSITIVE"  # noqa: S105  # PY-SEC-4: Synthetic fixture text used exclusively by tests.
WHITEOUT = OverlayItem(1, Kind.WHITEOUT, 0, (35, 80, 130, 110))


@pytest.mark.parametrize("whiteout", [False, True])
def test_save_strips_previews_private_data_and_alternate_images(
    *, whiteout: bool
) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=200, height=200)
        page.insert_text((40, 100), SECRET)
        preview = page.get_pixmap()
        other = pdf.new_page(width=200, height=200)
        image = other.insert_image((0, 0, 20, 20), pixmap=other.get_pixmap())
        thumb = other.insert_image((25, 0, 45, 20), pixmap=preview)
        other.clean_contents()
        pdf.xref_set_key(other.xref, "Contents", "null")
        pdf.xref_set_key(
            other.xref, "Resources", f"<< /XObject << /Primary {image} 0 R >> >>"
        )
        pdf.xref_set_key(image, "Alternates", f"[<< /Image {thumb} 0 R >>]")
        for page in pdf:
            pdf.xref_set_key(page.xref, "Thumb", f"{thumb} 0 R")
            pdf.xref_set_key(
                page.xref, "PieceInfo", f"<< /App << /Private {thumb} 0 R >> >>"
            )
        data = bake(PdfDocument(pdf), [WHITEOUT] if whiteout else [])

    with pymupdf.open("pdf", data) as saved:
        for page in saved:
            assert saved.xref_get_key(page.xref, "Thumb")[0] == "null"
            assert saved.xref_get_key(page.xref, "PieceInfo")[0] == "null"
        assert all(
            saved.xref_get_key(xref, "Alternates")[0] == "null"
            for xref in range(1, saved.xref_length())
        )
        assert all(
            not saved.xref_is_stream(xref)
            or saved.xref_get_key(xref, "Subtype")[1] != "/Image"
            or pymupdf.Pixmap(saved, xref).digest != preview.digest
            for xref in range(1, saved.xref_length())
        )


def test_page_metadata_is_stripped_only_on_whiteout_page() -> None:
    with pymupdf.open() as pdf:
        for index in range(2):
            page = pdf.new_page(width=200, height=200)
            payload = SECRET if index == 0 else "Unrelated"
            page.insert_text((40, 100), payload)
            xref = pdf.get_new_xref()
            pdf.update_object(xref, "<< /Type /Metadata /Subtype /XML >>")
            pdf.update_stream(xref, f"<title>{payload}</title>".encode())
            pdf.xref_set_key(page.xref, "Metadata", f"{xref} 0 R")
        data = bake(PdfDocument(pdf), [WHITEOUT])
    with pymupdf.open("pdf", data) as saved:
        assert saved.xref_get_key(saved[0].xref, "Metadata")[0] == "null"
        assert saved.xref_get_key(saved[1].xref, "Metadata")[0] == "xref"


def test_preview_copy_outside_page_resources_is_detected() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=200, height=200)
        page.insert_text((40, 100), SECRET)
        preview = page.get_pixmap()
        with pymupdf.open() as images:
            source = images.new_page()
            image = source.insert_image((0, 0, 20, 20), pixmap=preview)
            thumb = pdf.get_new_xref()
            pdf.update_object(thumb, images.xref_object(image))
            pdf.xref_set_key(thumb, "ColorSpace", "/DeviceRGB")
            pdf.update_stream(thumb, images.xref_stream(image))
        pdf.xref_set_key(page.xref, "Thumb", f"{thumb} 0 R")
        clone = pdf.get_new_xref()
        pdf.update_object(clone, "<<>>")
        pdf.xref_copy(thumb, clone)
        other = pdf.new_page()
        pdf.xref_set_key(other.xref, "Private", f"{clone} 0 R")
        document = PdfDocument(pdf)
        with pytest.raises(WhiteoutFallback, match=r"save.retained_image") as caught:
            bake(document, [WHITEOUT])
        assert caught.value.pages == {1}
        data = bake(document, [WHITEOUT], raster_pages=frozenset({1}))
        with pymupdf.open("pdf", data) as saved:
            assert not saved.xref_is_stream(clone)


def test_hidden_layer_under_whiteout_is_removed() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=200, height=200)
        layer = pdf.add_ocg("Hidden", on=False)
        page.insert_text((40, 100), SECRET, oc=layer)
        document = PdfDocument(pymupdf.open("pdf", pdf.tobytes()))
    try:
        with pytest.raises(WhiteoutFallback) as caught:
            bake(document, [WHITEOUT])
        assert caught.value.pages == {0}
        data = bake(document, [WHITEOUT], raster_pages=frozenset({0}))
        with pymupdf.open("pdf", data) as saved:
            assert min(saved[0].get_pixmap(clip=WHITEOUT.rect).samples) == 255
            assert all(
                SECRET.encode().hex().encode()
                not in (saved.xref_stream(xref) or b"").lower()
                for xref in range(1, saved.xref_length())
            )
    finally:
        document.close()


@pytest.mark.parametrize(
    "carrier", ["outline", "info", "private_stream", "opaque_stream"]
)
def test_document_payload_with_covered_text_is_rejected(carrier: str) -> None:
    with pymupdf.open() as pdf:
        pdf.new_page(width=200, height=200).insert_text((40, 100), SECRET)
        if carrier == "outline":
            pdf.set_toc([[1, SECRET, 1]])
        elif carrier == "info":
            pdf.set_metadata({"subject": SECRET})
        else:
            xref = pdf.get_new_xref()
            pdf.update_object(xref, "<<>>")
            payload = (
                gzip.compress(SECRET.encode())
                if carrier == "opaque_stream"
                else SECRET.encode()
            )
            pdf.update_stream(xref, payload)
            other = pdf.new_page()
            pdf.xref_set_key(other.xref, "Private", f"{xref} 0 R")
        document = PdfDocument(pdf)
        if carrier in ("private_stream", "opaque_stream"):
            with pytest.raises(
                WhiteoutFallback, match=r"save.retained_content"
            ) as caught:
                bake(document, [WHITEOUT])
            assert caught.value.pages == {1}
            data = bake(document, [WHITEOUT], raster_pages=frozenset({1}))
            with pymupdf.open("pdf", data) as saved:
                assert not saved.xref_is_stream(xref)
        else:
            with pytest.raises(SaveError, match=r"save.retained_content"):
                bake(document, [WHITEOUT])
