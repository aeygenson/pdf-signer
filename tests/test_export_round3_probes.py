"""Round 3 tester probes: legitimate tables must not be refused by the edge budget."""

from pathlib import Path

import openpyxl  # type: ignore[import-untyped]  # PY-TYPE-4: No openpyxl type marker.
import pymupdf
import pytest

from pdf_signer.core.export import ExportFormat
from tests.test_export_tester_probes import _export


def _rect_table(path: Path, rows: int, cols: int) -> None:
    with pymupdf.open() as document:
        page = document.new_page(width=600, height=800)
        for r in range(rows):
            for c in range(cols):
                x, y = 30 + c * 80, 40 + r * 20
                page.draw_rect(pymupdf.Rect(x, y, x + 80, y + 20))
                page.insert_text((x + 4, y + 14), f"r{r}c{c}", fontsize=8)
        document.save(path)


@pytest.mark.parametrize(("rows", "cols"), [(5, 4), (10, 5), (20, 6)])
def test_rect_drawn_table_exports_to_cells(
    tmp_path: Path, rows: int, cols: int
) -> None:
    source = tmp_path / "t.pdf"
    _rect_table(source, rows, cols)
    target = tmp_path / "t.xlsx"
    _export(source, ExportFormat.XLSX, target)
    sheet = openpyxl.load_workbook(target).worksheets[0]
    assert sheet.cell(1, 1).value == "r0c0"
    assert sheet.cell(rows, cols).value == f"r{rows - 1}c{cols - 1}"


@pytest.mark.parametrize(("rows", "cols"), [(10, 5), (25, 6)])
def test_line_drawn_table_exports_to_cells(
    tmp_path: Path, rows: int, cols: int
) -> None:
    source = tmp_path / "l.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=600, height=800)
        for c in range(cols + 1):
            page.draw_line((30 + c * 80, 40), (30 + c * 80, 40 + rows * 20))
        for r in range(rows + 1):
            page.draw_line((30, 40 + r * 20), (30 + cols * 80, 40 + r * 20))
        for r in range(rows):
            for c in range(cols):
                page.insert_text((34 + c * 80, 54 + r * 20), f"r{r}c{c}", fontsize=8)
        document.save(source)
    target = tmp_path / "l.xlsx"
    _export(source, ExportFormat.XLSX, target)
    assert openpyxl.load_workbook(target).worksheets[0].cell(rows, cols).value
