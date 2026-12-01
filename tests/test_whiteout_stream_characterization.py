import pymupdf
import pytest
from test_whiteout_verification import PHRASE, shared_form

from pdf_signer.core.save import SaveError
from pdf_signer.core.whiteout import verify_stream_text


@pytest.mark.parametrize("audited", [False, True])
def test_no_terms_returns_original_bytes(*, audited: bool) -> None:
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((40, 100), PHRASE)
        data = pdf.tobytes()
    result, pages = verify_stream_text(data, set(), {0: []} if audited else {})
    assert result is data
    assert pages == set()


@pytest.mark.parametrize("hidden", [False, True])
def test_rotated_optional_layer_and_payload_pages(*, hidden: bool) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        layer = pdf.add_ocg("Layer", on=not hidden)
        page.insert_text((40, 100), PHRASE, oc=layer)
        page.set_rotation(90)
        other = pdf.new_page()
        xref = pdf.get_new_xref()
        pdf.update_object(xref, "<<>>")
        pdf.update_stream(xref, PHRASE.encode())
        pdf.xref_set_key(other.xref, "Private", f"{xref} 0 R")
        data = pdf.tobytes()
    result, pages = verify_stream_text(data, {PHRASE}, {0: []})
    assert result is data
    assert pages == ({0, 1} if hidden else {1})


def test_shared_page_contents_preserve_visible_repeats() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((40, 100), PHRASE)
        contents = pdf.xref_get_key(page.xref, "Contents")[1]
        other = pdf.new_page()
        pdf.xref_set_key(other.xref, "Contents", contents)
        resource = pdf.xref_get_key(pdf[0].xref, "Resources")[1]
        pdf.xref_set_key(other.xref, "Resources", resource)
        data = pdf.tobytes()
    result, pages = verify_stream_text(data, {PHRASE}, {})
    assert result is data
    assert pages == set()


def test_clipped_form_is_removed_without_losing_visible_repeat() -> None:
    with shared_form() as pdf:
        pdf.delete_page(0)
        pdf[0].insert_text((40, 160), PHRASE)
        data = pdf.tobytes(garbage=1)
    result, pages = verify_stream_text(data, {PHRASE}, {})
    assert result != data
    assert pages == set()
    with pymupdf.open("pdf", result) as pdf:
        assert pdf[0].get_text().strip() == PHRASE


def test_retained_text_without_page_owner_is_rejected() -> None:
    with shared_form() as pdf:
        pdf.new_page()
        pdf.delete_pages([0, 1])
        with pytest.raises(SaveError, match=r"save\.retained_content"):
            verify_stream_text(pdf.tobytes(), {PHRASE}, {})


def test_invisible_repeat_on_flagged_page_is_rejected() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((40, 100), PHRASE)
        page.insert_text((40, 150), PHRASE, render_mode=3)
        with pytest.raises(SaveError, match=r"save\.retained_content"):
            verify_stream_text(pdf.tobytes(), {PHRASE}, {})
