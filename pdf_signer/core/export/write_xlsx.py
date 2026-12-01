"""Write detected PDF tables as Excel string cells."""

import re
from datetime import UTC, datetime
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import openpyxl  # type: ignore[import-untyped]  # PY-TYPE-4: No openpyxl type marker.
import openpyxl.drawing.spreadsheet_drawing as drawing  # type: ignore[import-untyped]  # PY-TYPE-4: No openpyxl type marker.
import openpyxl.worksheet._writer as worksheet_writer  # type: ignore[import-untyped]  # PY-TYPE-4: No openpyxl type marker.
import openpyxl.worksheet.worksheet as worksheet  # type: ignore[import-untyped]  # PY-TYPE-4: No openpyxl type marker.
import openpyxl.writer.excel as excel  # type: ignore[import-untyped]  # PY-TYPE-4: No openpyxl type marker.

from .model import ExportContent, TableBlock
from .text_clean import CELL_LIMIT, clean_text

_FORBIDDEN = re.compile(r"[\[\]:*?/\\]")


class _ExportExcelWriter(excel.ExcelWriter):  # type: ignore[misc]  # PY-TYPE-4: openpyxl has no typed writer base.
    """Stream the normal worksheet serializer into the ZIP member."""

    def write_worksheet(self, ws: worksheet.Worksheet) -> None:
        """Replace openpyxl 3.1.5's plaintext staging with a ZIP stream."""
        # This workbook contains only string cells, with no charts or images.
        ws._drawing = drawing.SpreadsheetDrawing()
        with self._archive.open(ws.path[1:], "w") as member:
            writer = worksheet_writer.WorksheetWriter(ws, out=member)
            try:
                writer.write()
            finally:
                writer.close()
        ws._rels = writer._rels
        self.manifest.append(ws)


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
    workbook.properties.modified = datetime.now(UTC).replace(tzinfo=None)
    with BytesIO() as output:
        with ZipFile(output, "w", ZIP_DEFLATED) as archive:
            _ExportExcelWriter(workbook, archive).write_data()
        return output.getvalue()
