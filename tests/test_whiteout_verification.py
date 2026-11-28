from pathlib import Path

import pymupdf
import pytest
from PySide6.QtWidgets import QMessageBox, QWidget
from pytestqt.qtbot import QtBot

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.fonts import overlay_font_path
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.save import SaveError
from pdf_signer.core.undo import AddItem
from pdf_signer.core.whiteout import WhiteoutFallback, verify_stream_text
from pdf_signer.i18n import tr
from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow

PHRASE = "Sample word"


Button = QMessageBox.StandardButton


def shared_form(*, visible: bool = False) -> pymupdf.Document:
    with pymupdf.open() as form:
        form.new_page(width=200, height=200).insert_text((40, 100), PHRASE)
        pdf = pymupdf.open()
        page = pdf.new_page(width=200, height=200)
        page.show_pdf_page(page.rect, form, 0)
        page = pdf.new_page(width=200, height=200)
        page.show_pdf_page(
            page.rect, form, 0, clip=None if visible else pymupdf.Rect(0, 0, 200, 40)
        )
    return pdf


def whiteout() -> OverlayItem:
    return OverlayItem(1, Kind.WHITEOUT, 0, (35, 80, 130, 110))


def test_clipped_shared_form_requires_verified_removal() -> None:
    with shared_form() as pdf:
        document = PdfDocument(pdf)
        with pytest.raises(WhiteoutFallback) as caught:
            bake(document, [whiteout()])
        pages = frozenset(caught.value.pages)
        assert pages == {1}
        assert_removed(bake(document, [whiteout()], raster_pages=pages))


def test_visible_repeated_text_does_not_require_fallback() -> None:
    with shared_form(visible=True) as pdf:
        data = bake(PdfDocument(pdf), [whiteout()])
        with pymupdf.open("pdf", data) as saved:
            assert PHRASE not in saved[0].get_text()
            assert PHRASE in saved[1].get_text()


@pytest.mark.parametrize("same_page", [True, False])
def test_hidden_stream_does_not_consume_visible_repeat(*, same_page: bool) -> None:
    with shared_form() as pdf:
        page = pdf[1] if same_page else pdf.new_page(width=200, height=200)
        page.insert_text((40, 150), PHRASE)
        document = PdfDocument(pdf)
        if same_page:
            data = bake(document, [whiteout()])
        else:
            with pytest.raises(WhiteoutFallback) as caught:
                bake(document, [whiteout()])
            assert caught.value.pages == {1}
            data = bake(document, [whiteout()], raster_pages=frozenset({1}))
        with pymupdf.open("pdf", data) as saved:
            assert [p.get_text().strip() for p in saved] == (
                ["", PHRASE] if same_page else ["", "", PHRASE]
            )
            assert (
                sum(
                    (saved.xref_stream(xref) or b"")
                    .lower()
                    .count(PHRASE.encode().hex().encode())
                    for xref in range(1, saved.xref_length())
                )
                == 1
            )


def test_covered_annotation_appearance_requires_verified_removal() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=200, height=200)
        page.add_freetext_annot((40, 85, 120, 105), PHRASE)
        document = PdfDocument(pdf)
        with pytest.raises(WhiteoutFallback) as caught:
            bake(document, [whiteout()])
        pages = frozenset(caught.value.pages)
        assert pages == {0}
        data = bake(document, [whiteout()], raster_pages=pages)
        assert_removed(data)
        with pymupdf.open("pdf", data) as saved:
            assert not saved[0].annot_xrefs()
            assert min(saved[0].get_pixmap(clip=(35, 80, 130, 110)).samples) == 255


def assert_removed(data: bytes) -> None:
    with pymupdf.open("pdf", data) as saved:
        assert all(PHRASE not in page.get_text() for page in saved)
        for xref in range(1, saved.xref_length()):
            stream = saved.xref_stream(xref) or b""
            assert PHRASE.encode() not in stream
            assert PHRASE.encode().hex().encode() not in stream.lower()


@pytest.mark.parametrize("approve", [True, False])
def test_save_prompts_before_rasterizing(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *, approve: bool
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    document = PdfDocument(shared_form())
    window.set_document(document)
    model = window.pages.editing_overlay.model
    mark = OverlayItem(2, Kind.CHECK, 1, (40, 80, 55, 95))
    for item in (whiteout(), mark):
        window.undo_stack.push(AddItem(model, item))
    target = tmp_path / "signed.pdf"
    target.write_bytes(b"existing target")

    def answer(
        _parent: QWidget, _title: str, message: str, _buttons: Button, default: Button
    ) -> Button:
        assert message == tr("save.whiteout_fallback", pages="2")
        assert default == QMessageBox.StandardButton.No
        return QMessageBox.StandardButton.Yes if approve else default

    monkeypatch.setattr(QMessageBox, "question", answer)
    assert window.editing.saving.write(target, overwrite=False) == approve
    if approve:
        data = target.read_bytes()
        assert_removed(data)
        with pymupdf.open("pdf", data) as saved:
            assert saved[1].get_images()[0][2:4] == (556, 556)
            assert saved[1].get_drawings()
    else:
        assert target.read_bytes() == b"existing target"
        assert window.document is document
        assert tuple(model.items()) == (whiteout(), mark)
        assert not window.undo_stack.isClean()
        window.undo_stack.setClean()


def test_cv_like_pdf_remains_vector(tmp_path: Path) -> None:
    path = tmp_path / "cv.pdf"
    with pymupdf.open() as pdf:
        for index in range(3):
            page = pdf.new_page()
            page.insert_text(
                (45, 60),
                ["Curriculum vitae", "Experience", "Education"][index],
                fontsize=22,
                fontname="tiro",
            )
            page.insert_text(
                (45, 100),
                "Личные данные",
                fontname="cv",
                fontfile=str(overlay_font_path()),
            )
            page.draw_line((45, 117), (540, 117))
            page.insert_text((45, 150), "Email: placeholder@example.test")
        pdf.save(path)

    document = PdfDocument.open(path)
    try:
        covered = OverlayItem(1, Kind.WHITEOUT, 0, (44, 136, 500, 154))
        data = bake(document, [covered])
    finally:
        document.close()
    with pymupdf.open("pdf", data) as saved:
        assert "Curriculum vitae" in saved[0].get_text()
        assert "Личные данные" in saved[0].get_text()
        assert "placeholder@example.test" not in saved[0].get_text()
        assert all(not page.get_images() for page in saved)


def test_retained_text_on_disabled_optional_layer() -> None:
    with pymupdf.open() as pdf:
        pdf.new_page(width=200, height=200).insert_text((40, 100), PHRASE)
        page = pdf.new_page(width=200, height=200)
        layer = pdf.add_ocg("Hidden", on=False)
        page.insert_text((40, 100), PHRASE, oc=layer)
        document = PdfDocument(pymupdf.open("pdf", pdf.tobytes()))
        try:
            with pytest.raises(WhiteoutFallback) as caught:
                bake(document, [whiteout()])
            assert caught.value.pages == {1}
            assert_removed(bake(document, [whiteout()], raster_pages=frozenset({1})))
        finally:
            document.close()


def test_document_payload_with_covered_text_fails_before_write() -> None:
    with pymupdf.open() as pdf:
        pdf.new_page(width=200, height=200)
        pdf.set_xml_metadata(f"<document><name>{PHRASE}</name></document>")
        with pytest.raises(SaveError) as caught:
            verify_stream_text(
                pdf.tobytes(), {PHRASE}, {0: [pymupdf.Rect(whiteout().rect)]}
            )
        assert type(caught.value) is SaveError
        assert caught.value.key == "save.retained_content"


def test_extractable_text_behind_opaque_rectangle_does_not_count_as_visible() -> None:
    with pymupdf.open() as pdf:
        pdf.new_page(width=200, height=200).insert_text((40, 100), PHRASE)
        page = pdf.new_page(width=200, height=200)
        page.insert_text((40, 100), PHRASE)
        page.draw_rect(whiteout().rect, color=None, fill=(1, 1, 1))
        assert PHRASE in page.get_text()
        document = PdfDocument(pdf)
        with pytest.raises(WhiteoutFallback) as caught:
            bake(document, [whiteout()])
        assert caught.value.pages == {1}
        assert_removed(bake(document, [whiteout()], raster_pages=frozenset({1})))
