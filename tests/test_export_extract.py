import sys
from io import BytesIO
from pathlib import Path
from stat import S_IMODE
from threading import Event
from xml.etree import ElementTree
from zipfile import ZIP_STORED, ZipFile

import openpyxl  # type: ignore[import-untyped]  # PY-TYPE-4: No openpyxl type marker.
import pymupdf
import pytest
from docx import Document
from export_sample import export_sample
from PIL import Image

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.export import (
    ExportCancelled,
    ExportError,
    ExportFormat,
    Guard,
    build_export,
    extract,
    limits,
    write_export,
)
from pdf_signer.core.export.extract import Extractor
from pdf_signer.core.export.model import ExportJob, ImageBlock, Paragraph, TableBlock
from pdf_signer.core.export.snapshot import make_job
from pdf_signer.core.overlay import Kind, OverlayItem


def _extract(job: ExportJob, guard: Guard) -> Extractor:
    extractor = Extractor(job, guard)
    try:
        while not extractor.step():
            guard.check()
    finally:
        extractor.close()
    return extractor


@pytest.mark.parametrize("fmt", tuple(ExportFormat))
def test_export_from_pdf_reads_back(tmp_path: Path, fmt: ExportFormat) -> None:
    source = tmp_path / "sample.pdf"
    export_sample(source)
    before = source.read_bytes(), source.stat().st_mtime_ns
    document = PdfDocument.open(source)
    guard = Guard(Event())
    try:
        job = make_job(document, (), {}, fmt, "Page {n}", guard=guard)
    finally:
        document.close()
    content = _extract(job, guard).content()
    target = tmp_path / f"output.{fmt}"
    write_export(
        build_export(content, fmt, job.sheet_prefix, guard), fmt, target, private=False
    )
    assert (source.read_bytes(), source.stat().st_mtime_ns) == before
    if fmt is ExportFormat.DOCX:
        word = Document(str(target))
        assert [paragraph.text for paragraph in word.paragraphs if paragraph.text] == [
            "First paragraph for the export",
            "Second paragraph stays separate",
        ]
        assert len(word.inline_shapes) == 1
        assert word.tables[0].cell(1, 1).text == "=1+1"
    elif fmt is ExportFormat.XLSX:
        book = openpyxl.load_workbook(target)
        try:
            sheet = book["Page 1"]
            assert sheet["B2"].value == "=1+1"
            assert all(cell.data_type == "s" for row in sheet for cell in row)
        finally:
            book.close()
    else:
        _assert_odf(target, fmt)


def _assert_odf(target: Path, fmt: ExportFormat) -> None:
    with ZipFile(target) as package:
        assert package.namelist()[0] == "mimetype"
        assert package.getinfo("mimetype").compress_type == ZIP_STORED
        root = ElementTree.fromstring(package.read("content.xml"))  # noqa: S314  # PY-SEC-1: Parses XML written by this test.
        paragraphs = [node.text for node in root.findall(".//{*}p")]
        assert "=1+1" in paragraphs
        assert len(root.findall(".//{*}table-cell")) == 4
        columns_attr = (
            "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}number-columns-repeated"
        )
        assert root.find(f".//{{*}}table-column[@{columns_attr}='2']") is not None
        if fmt is ExportFormat.ODT:
            assert paragraphs[:2] == [
                "First paragraph for the export",
                "Second paragraph stays separate",
            ]
            assert len(root.findall(".//{*}image")) == 1


@pytest.mark.parametrize(
    ("fmt", "text", "whiteouts", "key"),
    [
        (ExportFormat.DOCX, "", False, "export.no_text"),
        (ExportFormat.ODT, "", True, "export.empty"),
        (
            ExportFormat.XLSX,
            "Sufficient text without a table",
            False,
            "export.no_tables",
        ),
    ],
)
def test_missing_export_content(
    fmt: ExportFormat, text: str, key: str, *, whiteouts: bool
) -> None:
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((30, 30), text)
        job = ExportJob(pdf.tobytes(), (), whiteouts, fmt, "Page {n}")
    with pytest.raises(ExportError) as failure:
        _extract(job, Guard(Event())).content()
    assert failure.value.key == key


def test_baked_export_uses_whiteouts_page_order_and_added_items(tmp_path: Path) -> None:
    source = tmp_path / "edits.pdf"
    with pymupdf.open() as pdf:
        for text in (
            "First original retained",
            "Second original retained",
            "Deleted page text",
        ):
            pdf.new_page().insert_text((36, 52), text)
        pdf[0].insert_text((36, 88), "Secretword")
        pdf.save(source)
    document = PdfDocument.open(source)
    document.set_order((1, 0))
    document.rotate(1, 90)
    items = (
        OverlayItem(1, Kind.WHITEOUT, 0, (36, 75, 55, 92)),
        OverlayItem(2, Kind.TEXT, 0, (36, 120, 150, 145), text="Typed overlay"),
        OverlayItem(3, Kind.DATE, 0, (36, 150, 150, 175), text="2026-12-01"),
        OverlayItem(4, Kind.CHECK, 0, (36, 180, 54, 198)),
    )
    guard = Guard(Event())
    try:
        job = make_job(document, items, {}, ExportFormat.DOCX, "Page {n}", guard=guard)
        assert document.order == (1, 0)
        assert document.rotation(1) == 90
        assert job.marks[0].box == document.geometry(1).rect_to_display(items[-1].rect)
    finally:
        document.close()
    pages = _extract(job, guard).content().pages
    paragraphs = [
        [
            "".join(run.text for run in block.runs)
            for block in page.blocks
            if isinstance(block, Paragraph)
        ]
        for page in pages
    ]
    assert paragraphs[0] == ["Second original retained"]
    assert {"First original retained", "Typed overlay", "2026-12-01"} <= set(
        paragraphs[1]
    )
    assert "Secretword" not in " ".join(paragraphs[1])
    assert any(isinstance(block, ImageBlock) for block in pages[1].blocks)


def test_signature_keeps_alpha_and_orientation_on_rotated_export(
    tmp_path: Path,
) -> None:
    source = tmp_path / "signature.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((36, 52), "Text retained alongside the signature")
        pdf.save(source)
    with BytesIO() as buffer, Image.new("RGBA", (24, 16), (0, 0, 0, 0)) as image:
        image.putpixel((0, 0), (0, 64, 192, 255))
        image.save(buffer, format="PNG")
        png = buffer.getvalue()
    document = PdfDocument.open(source)
    try:
        document.rotate(0, 90)
        item = OverlayItem(1, Kind.SIGNATURE, 0, (36, 70, 60, 86), image="ink")
        guard = Guard(Event())
        job = make_job(
            document, (item,), {"ink": png}, ExportFormat.DOCX, "Page {n}", guard=guard
        )
    finally:
        document.close()
    blocks = _extract(job, guard).content().pages[0].blocks
    signatures = [block for block in blocks if isinstance(block, ImageBlock)]
    assert len(signatures) == 1
    with Image.open(BytesIO(signatures[0].data)) as signature:
        assert signature.size == (16, 24)
        assert signature.getpixel((15, 0)) == (0, 64, 192, 255)
        assert signature.getpixel((0, 0)) == (0, 0, 0, 0)


def test_encrypted_snapshot_exports_to_private_file(tmp_path: Path) -> None:
    source = tmp_path / "locked.pdf"
    fixture_key = "example"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text(
            (36, 52), "Authenticated text retained in the export"
        )
        pdf.save(source, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=fixture_key)
    document = PdfDocument.open(source, password=fixture_key)
    target = tmp_path / "locked.odt"
    target.touch(mode=0o644)
    try:
        guard = Guard(Event())
        assert document.was_encrypted
        job = make_job(document, (), {}, ExportFormat.ODT, "Page {n}", guard=guard)
        result = build_export(
            _extract(job, guard).content(), job.fmt, job.sheet_prefix, guard
        )
        write_export(result, job.fmt, target, private=document.was_encrypted)
    finally:
        document.close()
    assert target.is_file()
    if sys.platform != "win32":
        assert S_IMODE(target.stat().st_mode) == 0o600


def test_snapshot_limits_and_cancel(monkeypatch: pytest.MonkeyPatch) -> None:
    with pymupdf.open() as pdf:
        pdf.new_page()
        job = ExportJob(
            pdf.tobytes(),
            (),
            had_whiteouts=False,
            fmt=ExportFormat.DOCX,
            sheet_prefix="Page {n}",
        )
    event = Event()
    event.set()
    with pytest.raises(ExportCancelled):
        Extractor(job, Guard(event))
    with monkeypatch.context() as patch:
        patch.setattr(extract, "MAX_PDF_BYTES", len(job.data) - 1)
        with pytest.raises(ExportError, match=r"export\.too_large"):
            Extractor(job, Guard(Event()))
    guard = Guard(Event())
    monkeypatch.setattr(limits, "monotonic", lambda: guard.deadline)
    with pytest.raises(ExportError, match=r"export\.timeout"):
        Extractor(job, guard)


@pytest.mark.parametrize("data", [b"garbage", b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog"])
def test_invalid_snapshot_gets_clear_error(data: bytes) -> None:
    job = ExportJob(
        data, (), had_whiteouts=False, fmt=ExportFormat.DOCX, sheet_prefix="Page {n}"
    )
    with pytest.raises(ExportError, match=r"export\.failed"):
        Extractor(job, Guard(Event()))


def test_rotated_table_uses_displayed_rows(tmp_path: Path) -> None:
    source = tmp_path / "table.pdf"
    export_sample(source)
    with pymupdf.open(source) as pdf:
        pdf[0].set_rotation(90)
        guard = Guard(Event())
        job = ExportJob(
            pdf.tobytes(),
            (),
            had_whiteouts=False,
            fmt=ExportFormat.XLSX,
            sheet_prefix="Page {n}",
        )
    blocks = _extract(job, guard).content().pages[0].blocks
    assert [block.rows for block in blocks if isinstance(block, TableBlock)] == [
        (("Gamma", "Alpha"), ("=1+1", "Beta"))
    ]


def test_export_counts_tables_beyond_the_limit(tmp_path: Path) -> None:
    source = tmp_path / "table.pdf"
    export_sample(source)
    with pymupdf.open(source) as page, pymupdf.open() as pdf:
        for _ in range(60):
            pdf.insert_pdf(page)
        job = ExportJob(
            pdf.tobytes(),
            (),
            had_whiteouts=False,
            fmt=ExportFormat.XLSX,
            sheet_prefix="Page {n}",
        )
    content = _extract(job, Guard(Event())).content()
    assert content.skipped_tables == 10
    assert (
        sum(
            isinstance(block, TableBlock)
            for page_content in content.pages
            for block in page_content.blocks
        )
        == 50
    )
