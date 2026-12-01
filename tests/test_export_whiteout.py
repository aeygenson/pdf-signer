from pathlib import Path
from threading import Event

import pymupdf
import pytest
from export_sample import export_sample

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.export import ExportError, ExportFormat, Guard
from pdf_signer.core.export.extract import Extractor
from pdf_signer.core.export.model import ImageBlock, TableBlock
from pdf_signer.core.export.snapshot import make_job
from pdf_signer.core.overlay import Kind, OverlayItem


def test_whiteout_removes_covered_image_and_table_value(tmp_path: Path) -> None:
    source = tmp_path / "sample.pdf"
    export_sample(source)
    document = PdfDocument.open(source)
    guard = Guard(Event())
    items = (
        OverlayItem(1, Kind.WHITEOUT, 0, (30, 105, 80, 155)),
        OverlayItem(2, Kind.WHITEOUT, 0, (43, 215, 82, 234)),
    )
    try:
        job = make_job(document, items, {}, ExportFormat.DOCX, "Page {n}", guard=guard)
    finally:
        document.close()
    extractor = Extractor(job, guard)
    try:
        assert extractor.step()
        blocks = extractor.content().pages[0].blocks
    finally:
        extractor.close()
    assert not any(isinstance(block, ImageBlock) for block in blocks)
    assert [block.rows for block in blocks if isinstance(block, TableBlock)] == [
        (("Alpha", "Beta"), ("", "=1+1"))
    ]


def test_whiteout_fallback_fails_export_before_extraction() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((40, 60), "Some real source text for export")
        page.add_text_annot((40, 90), "Covered annotation")
        document = PdfDocument(pdf)
        cover = OverlayItem(1, Kind.WHITEOUT, 0, (38, 87, 65, 115))
        with pytest.raises(ExportError, match=r"export\.whiteout_fallback"):
            make_job(
                document,
                (cover,),
                {},
                ExportFormat.DOCX,
                "Page {n}",
                guard=Guard(Event()),
            )
