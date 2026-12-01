"""Round 4 tester probes: drawing budget keeps realistic tables and bounds hostile pages."""

import time
from pathlib import Path

import openpyxl  # type: ignore[import-untyped]  # PY-TYPE-4: No openpyxl type marker.
import pymupdf
import pytest
from test_export_tester_probes import _export

from pdf_signer.core.export import ExportError, ExportFormat


@pytest.mark.parametrize(
    ("tops", "rows", "cols", "cell_width", "expected"),
    [
        pytest.param((40, 420), 15, 5, 100, ("t40r0c0", "t420r14c4"), id="two-tables"),
        pytest.param((40,), 30, 8, 65, ("t40r0c0", "t40r29c7"), id="large-table"),
    ],
)
def test_rect_tables_on_one_page_export(
    tmp_path: Path,
    *,
    tops: tuple[int, ...],
    rows: int,
    cols: int,
    cell_width: int,
    expected: tuple[str, str],
) -> None:
    source = tmp_path / "two.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=600, height=800)
        for top in tops:
            for r in range(rows):
                for c in range(cols):
                    x, y = 30 + c * cell_width, top + r * 22
                    page.draw_rect(pymupdf.Rect(x, y, x + cell_width, y + 22))
                    page.insert_text((x + 4, y + 15), f"t{top}r{r}c{c}", fontsize=8)
        document.save(source)
    target = tmp_path / "two.xlsx"
    _export(source, ExportFormat.XLSX, target)
    workbook = openpyxl.load_workbook(target)
    values = {
        cell.value
        for sheet in workbook.worksheets
        for row in sheet.iter_rows()
        for cell in row
    }
    assert set(expected) <= values


def test_many_distinct_lines_page_is_bounded(tmp_path: Path) -> None:
    source = tmp_path / "hostile.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=600, height=800)
        page.insert_text((40, 40), "Text above the hostile line grid", fontsize=10)
        shape = page.new_shape()
        for i in range(1500):
            shape.draw_line((i * 0.37, 0), (i * 0.37, 790))
            shape.draw_line((0, i * 0.5), (590, i * 0.5))
        shape.finish()
        shape.commit()
        document.save(source)
    started = time.monotonic()
    failure = None
    try:
        _export(source, ExportFormat.XLSX, tmp_path / "h.xlsx")
    except ExportError as error:
        failure = error
    if failure is not None:
        assert "too_large" in str(failure) or failure.args
    assert time.monotonic() - started < 20
    assert not any(p.suffix == ".tmp" for p in tmp_path.iterdir())


@pytest.mark.parametrize("fmt", [ExportFormat.DOCX, ExportFormat.ODT])
def test_dense_page_text_formats_still_export(
    tmp_path: Path, fmt: ExportFormat
) -> None:
    source = tmp_path / "d.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=600, height=800)
        page.insert_text((40, 40), "Keep this text from the ruled page", fontsize=10)
        for i in range(300):
            page.draw_line((i, 0), (i, 790))
        document.save(source)
    target = tmp_path / f"d.{fmt.value}"
    content = _export(source, fmt, target)
    assert target.stat().st_size > 0
    assert content.skipped_tables == 1
