"""Write detected PDF tables as Excel string cells."""

import re
from io import BytesIO

import openpyxl  # type: ignore[import-untyped]  # PY-TYPE-4: No openpyxl type marker.

from .model import ExportContent, TableBlock
from .text_clean import CELL_LIMIT, clean_text

_FORBIDDEN = re.compile(r"[\[\]:*?/\\]")


def build_xlsx(content: ExportContent, sheet_prefix: str) -> bytes:
    """Build an Excel workbook with one sheet per page containing tables."""
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    for number, page in enumerate(content.pages, start=1):
        tables = [block for block in page.blocks if isinstance(block, TableBlock)]
        if not tables:
            continue
        title = _FORBIDDEN.sub("", clean_text(sheet_prefix.replace("{n}", str(number))))
        sheet = workbook.create_sheet(title[:31] or str(number))
        row_index = 1
        for table in tables:
            for row in table.rows:
                for column, value in enumerate(row, start=1):
                    cell = sheet.cell(row_index, column, clean_text(value)[:CELL_LIMIT])
                    cell.data_type = "s"
                row_index += 1
            row_index += 1
    with BytesIO() as output:
        workbook.save(output)
        return output.getvalue()
