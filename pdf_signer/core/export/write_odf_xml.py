"""Build XML fragments for text and spreadsheet OpenDocument files."""

from xml.sax.saxutils import escape, quoteattr

from .model import TableBlock
from .text_clean import CELL_LIMIT, clean_text

NAMESPACES = (
    'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
    'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
    'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
    'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
    'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" '
    'xmlns:xlink="http://www.w3.org/1999/xlink" office:version="1.3"'
)


def table_xml(name: str, tables: tuple[TableBlock, ...]) -> str:
    """Serialize one ODF table or sheet, with text-only cells."""
    columns = max((len(row) for block in tables for row in block.rows), default=1)
    # Writer uses the declarations to build the grid when importing a text table.
    grid = f'<table:table-column table:number-columns-repeated="{columns}"/>'
    rows: list[str] = []
    for block in tables:
        if rows:
            rows.append("<table:table-row><table:table-cell/></table:table-row>")
        for row in block.rows:
            cells = "".join(
                '<table:table-cell office:value-type="string"><text:p>'
                f"{escape(clean_text(value)[:CELL_LIMIT])}"
                "</text:p></table:table-cell>"
                for value in row
            )
            rows.append(f"<table:table-row>{cells}</table:table-row>")
    return (
        f"<table:table table:name={quoteattr(name)}>{grid}{''.join(rows)}</table:table>"
    )
