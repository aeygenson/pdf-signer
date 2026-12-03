import pymupdf
import pytest
from copy_sample import CYRILLIC, FONT, SAMPLE_TEXT, insert_lines

from pdf_signer.core import pagetext
from pdf_signer.core.pagetext import TextStatus, read_page_text


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_stream_order_and_geometry(rotation: int) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=240, height=200)
        insert_lines(page)
        page.set_cropbox(pymupdf.Rect(10, 12, 230, 190))
        page.set_rotation(rotation)
        data = read_page_text(page)
        assert data.status == TextStatus.OK
        assert data.copy_text(0, len(data.text), []) == SAMPLE_TEXT
        word = page.search_for("Latin")[0]
        selected = data.runs(0, 5, [])[0]
        assert selected.bbox == pytest.approx(tuple(word))
        assert data.caret_at(word.x0 - 1, word.y0, 3) == 0
        assert data.caret_at(word.x1 - 0.1, word.y0, 3) == 5
        assert data.caret_at(word.x0, -20, 3) is None
        assert data.caret_at(word.x0, -20, None) == 0
        for target, expected in (
            ("Latin", (0, 5)),
            ("Привет", (12, 18)),
            ("!", (10, 11)),
            (" ", None),
        ):
            box = page.search_for(target)
            if target == " ":
                x0, y0, x1, y1 = data.runs(5, 6, [])[0].bbox
            else:
                x0, y0, x1, y1 = tuple(box[0])
            assert data.word_at((x0 + x1) / 2, (y0 + y1) / 2, 0) == expected


def test_strict_whiteout_overlap_and_line_separator() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        insert_lines(page)
        data = read_page_text(page)
        x0, y0, x1, y1 = data.runs(0, 1, [])[0].bbox
        assert (
            data.copy_text(0, len(data.text), [(x0, y0, (x0 + x1) / 2, y1)])
            == SAMPLE_TEXT[1:]
        )
        first = data.lines[0].bbox
        assert data.copy_text(0, len(data.text), [first]) == CYRILLIC


def test_ligature_expands() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((30, 50), "ﬁ", fontname="dejavu", fontfile=str(FONT))
        data = read_page_text(page)
        assert data.text == "fi"
        assert data.caret_at(30, 45, 3) == 0
        assert data.caret_at(36, 45, 3) == 2
        assert data.copy_text(0, 2, [(30, 39, 33, 53)]) == ""


def test_rotated_form_widget_text_is_excluded() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=240, height=200)
        page.insert_text((25, 35), "Page body")
        widget = pymupdf.Widget()
        widget.field_name = "example"
        widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
        widget.rect = pymupdf.Rect(20, 20, 170, 55)
        widget.field_value = "Widget value"
        page.add_widget(widget)
        page.add_freetext_annot(pymupdf.Rect(10, 60, 150, 90), "Page note")
        page.set_rotation(90)
        page = pdf.reload_page(page)
        data = read_page_text(page)
        assert data.text == "Page body\nPage note"
        assert data.lines[0].bbox == pytest.approx(
            tuple(page.search_for("Page body")[0])
        )


@pytest.mark.parametrize("limit", ["MAX_CHARS", "MAX_LINES"])
def test_text_limit(limit: str, monkeypatch: pytest.MonkeyPatch) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        insert_lines(page)
        monkeypatch.setattr(pagetext, limit, 1)
        assert read_page_text(page).status == TextStatus.TOO_MUCH


def test_empty_and_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(**_kwargs: object) -> pymupdf.TextPage:
        raise RuntimeError("extraction failed")

    with pymupdf.open() as pdf:
        page = pdf.new_page()
        assert read_page_text(page).status == TextStatus.EMPTY
        monkeypatch.setattr(page, "get_textpage", fail)
        assert read_page_text(page).status == TextStatus.FAILED


def test_controls_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    chars = "a\x00\x01\tb\ud800\ufffe\uffff"
    raw = {
        "blocks": [
            {
                "lines": [
                    {
                        "dir": (1, 0),
                        "spans": [
                            {
                                "chars": [
                                    {"c": char, "bbox": (index, 0, index + 1, 1)}
                                    for index, char in enumerate(chars)
                                ]
                            }
                        ],
                    }
                ]
            }
        ]
    }
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        textpage = page.get_textpage()
        monkeypatch.setattr(textpage, "extractRAWDICT", lambda: raw)
        monkeypatch.setattr(page, "get_textpage", lambda **_kwargs: textpage)
        assert read_page_text(page).text == "a\tb"
