import time

import pymupdf
import pytest
from copy_sample import FONT, insert_lines

from pdf_signer.core.pagetext import PageText, TextStatus, read_page_text


def _page_with(pdf: pymupdf.Document, lines: list[str]) -> pymupdf.Page:
    page = pdf.new_page(width=400, height=400)
    for index, text in enumerate(lines):
        page.insert_text(
            (20, 30 + index * 12),
            text,
            fontsize=8,
            fontname="dejavu",
            fontfile=str(FONT),
        )
    return page


def test_real_huge_page_is_too_much_and_quick() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=400, height=400)
        for row in range(700):
            page.insert_text((5, 5 + row * 0.55), "y" * 300, fontsize=0.5)
        started = time.monotonic()
        data = read_page_text(page)
        assert time.monotonic() - started < 20
        assert data.status == TextStatus.TOO_MUCH
        assert data.text == ""
        assert data.copy_text(0, 10, []) == ""
        assert data.caret_at(10, 10, None) is None
        assert data.word_at(10, 10, 3) is None


def test_underscore_digits_and_cyrillic_word() -> None:
    with pymupdf.open() as pdf:
        page = _page_with(pdf, ["foo_bar9 baz", "Ёжик-тест"])
        data = read_page_text(page)
        assert data.status == TextStatus.OK
        assert data.text == "foo_bar9 baz\nЁжик-тест"
        for word, span in (("foo_bar9", (0, 8)), ("Ёжик", (13, 17))):
            box = page.search_for(word)[0]
            assert data.word_at((box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2, 0) == span


@pytest.mark.parametrize(
    ("start", "end"), [(5, 2), (-3, 4), (0, 10**6), (10**6, 10**7)]
)
def test_copy_text_is_robust_to_odd_ranges(start: int, end: int) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        insert_lines(page)
        data = read_page_text(page)
        text = data.copy_text(start, end, [])
        assert text in data.text.replace("\n", "") or text.replace(
            "\n", ""
        ) in data.text.replace("\n", "")
        assert len(text) <= len(data.text)
        data.runs(start, end, [])


def test_empty_page_queries() -> None:
    with pymupdf.open() as pdf:
        data: PageText = read_page_text(pdf.new_page())
        assert data.status == TextStatus.EMPTY
        assert data.caret_at(5, 5, None) is None
        assert data.caret_at(5, 5, 3) is None
        assert data.word_at(5, 5, 3) is None
        assert data.copy_text(0, 5, []) == ""
        assert data.runs(0, 5, []) == []


def test_whole_page_cover_gives_nothing_and_non_overlap_keeps_all() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        insert_lines(page)
        data = read_page_text(page)
        whole = (0.0, 0.0, 1000.0, 1000.0)
        assert data.copy_text(0, len(data.text), [whole]) == ""
        far = (500.0, 500.0, 600.0, 600.0)
        assert data.copy_text(0, len(data.text), [far]) == data.text
        assert data.copy_text(0, len(data.text), [(0, 0, 1, 1)]) == data.text
