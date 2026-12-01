"""Write the neutral export content as a Word document."""

from io import BytesIO

from docx import Document
from docx.document import Document as WordDocument
from docx.shared import Pt

from .model import ExportContent, ImageBlock, Paragraph, TableBlock
from .text_clean import CELL_LIMIT, PARAGRAPH_LIMIT, clean_text

_MARGIN = 54


def _add_paragraph(document: WordDocument, block: Paragraph) -> None:
    paragraph = document.add_paragraph()
    remaining = PARAGRAPH_LIMIT
    for span in block.runs:
        # Retain the separator between runs after normalizing their whitespace.
        text = clean_text(f"x{span.text}x")[1:-1][:remaining]
        run = paragraph.add_run(text)
        run.bold = span.bold
        run.italic = span.italic
        run.font.size = Pt(span.size)
        remaining -= len(text)
        if not remaining:
            break


def _add_table(document: WordDocument, block: TableBlock) -> None:
    table = document.add_table(
        rows=len(block.rows),
        cols=max((len(row) for row in block.rows), default=0),
        style="Table Grid",
    )
    for target, values in zip(table.rows, block.rows, strict=True):
        for cell, value in zip(target.cells, values, strict=False):
            cell.text = clean_text(value)[:CELL_LIMIT]


def build_docx(content: ExportContent) -> bytes:
    """Build a Word package with paragraphs, images, and tables."""
    document = Document()
    first = next(iter(content.pages), None)
    if first is None:
        raise ValueError("Export content is empty")
    section = document.sections[0]
    section.page_width = Pt(first.width_pt)
    section.page_height = Pt(first.height_pt)
    section.top_margin = section.bottom_margin = Pt(_MARGIN)
    section.left_margin = section.right_margin = Pt(_MARGIN)
    width = max(1, first.width_pt - 2 * _MARGIN)
    for page in content.pages:
        for block in page.blocks:
            if isinstance(block, Paragraph):
                _add_paragraph(document, block)
            elif isinstance(block, ImageBlock):
                document.add_picture(
                    BytesIO(block.data), width=Pt(min(block.width_pt, width))
                )
            else:
                _add_table(document, block)
    with BytesIO() as output:
        document.save(output)
        return output.getvalue()
