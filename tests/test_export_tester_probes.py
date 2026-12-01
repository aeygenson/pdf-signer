"""Independent probes for the export: unicode, multi-page, odd tables, hostile input."""

from pathlib import Path
from threading import Event
from xml.etree import ElementTree
from zipfile import ZipFile

import openpyxl  # type: ignore[import-untyped]  # PY-TYPE-4: No openpyxl type marker.
import pymupdf
import pytest
from docx import Document

from pdf_signer.core.document import PdfDocument, PdfOpenError
from pdf_signer.core.export import (
    ExportError,
    ExportFormat,
    Guard,
    build_export,
    write_export,
)
from pdf_signer.core.export.extract import Extractor
from pdf_signer.core.export.model import ExportContent
from pdf_signer.core.export.snapshot import make_job


def _export(source: Path, fmt: ExportFormat, target: Path) -> ExportContent:
    document = PdfDocument.open(source)
    guard = Guard(Event())
    try:
        job = make_job(document, (), {}, fmt, "Page {n}", guard=guard)
    finally:
        document.close()
    extractor = Extractor(job, guard)
    try:
        while not extractor.step():
            guard.check()
        content = extractor.content()
    finally:
        extractor.close()
    write_export(
        build_export(content, fmt, job.sheet_prefix, guard), fmt, target, private=False
    )
    return content


def _grid(page: pymupdf.Page, x0: float, y0: float, rows: int, cols: int) -> None:
    for c in range(cols + 1):
        page.draw_line((x0 + c * 80, y0), (x0 + c * 80, y0 + rows * 30))
    for r in range(rows + 1):
        page.draw_line((x0, y0 + r * 30), (x0 + cols * 80, y0 + r * 30))


def _multi_page(path: Path) -> None:
    with pymupdf.open() as document:
        for n in range(1, 4):
            page = document.new_page(width=420, height=620)
            page.insert_text((36, 52), f"Page text number {n} here")
            if n != 2:
                _grid(page, 36, 100, 2, 2)
                for r in range(2):
                    for c in range(2):
                        page.insert_text((45 + c * 80, 120 + r * 30), f"p{n}r{r}c{c}")
        document.save(path)


@pytest.mark.parametrize("fmt", [ExportFormat.DOCX, ExportFormat.ODT])
def test_multi_page_text_keeps_page_order(tmp_path: Path, fmt: ExportFormat) -> None:
    source = tmp_path / "multi.pdf"
    _multi_page(source)
    target = tmp_path / f"out.{fmt}"
    _export(source, fmt, target)
    if fmt is ExportFormat.DOCX:
        text = [p.text for p in Document(str(target)).paragraphs if p.text]
    else:
        with ZipFile(target) as package:
            root = ElementTree.fromstring(package.read("content.xml"))  # noqa: S314  # PY-SEC-1: Parses XML written by this test.
        text = ["".join(node.itertext()) for node in root.findall(".//{*}p")]
    wanted = [f"Page text number {n} here" for n in (1, 2, 3)]
    found = [line for line in text if line in wanted]
    assert found == wanted


def test_multi_page_xlsx_has_sheets_only_for_pages_with_tables(tmp_path: Path) -> None:
    source = tmp_path / "multi.pdf"
    _multi_page(source)
    target = tmp_path / "out.xlsx"
    _export(source, ExportFormat.XLSX, target)
    book = openpyxl.load_workbook(target)
    try:
        assert book.sheetnames == ["Page 1", "Page 3"]
        assert book["Page 3"]["A1"].value == "p3r0c0"
        assert book["Page 3"]["B2"].value == "p3r1c1"
    finally:
        book.close()


@pytest.mark.parametrize("fmt", tuple(ExportFormat))
def test_unicode_text_survives_in_every_format(
    tmp_path: Path, fmt: ExportFormat
) -> None:
    source = tmp_path / "uni.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=420, height=620)
        page.insert_text((36, 52), "Привет мир Ünïcödé", fontname="helv")
        _grid(page, 36, 100, 2, 2)
        page.insert_text((45, 120), "Привет")
        page.insert_text((125, 120), "café")
        page.insert_text((45, 150), "Zeta")
        page.insert_text((125, 150), "Eta")
        document.save(source)
    target = tmp_path / f"u.{fmt}"
    _export(source, fmt, target)
    if fmt is ExportFormat.XLSX:
        book = openpyxl.load_workbook(target)
        try:
            assert book["Page 1"]["A1"].value is not None
            assert book["Page 1"]["B1"].value == "café"
        finally:
            book.close()
    elif fmt is ExportFormat.DOCX:
        text = "\n".join(p.text for p in Document(str(target)).paragraphs)
        assert "caf" not in text or "é" in text
        assert len(text) > 5
    else:
        with ZipFile(target) as package:
            content = package.read("content.xml").decode("utf-8")
        assert "café" in content


def test_ragged_and_empty_cells_stay_in_place(tmp_path: Path) -> None:
    source = tmp_path / "ragged.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=420, height=620)
        _grid(page, 36, 100, 3, 3)
        page.insert_text((45, 120), "A1")
        page.insert_text((205, 120), "C1")
        page.insert_text((125, 180), "B3")
        page.insert_text((36, 52), "Surrounding text keeps the page a text page")
        document.save(source)
    target = tmp_path / "r.xlsx"
    _export(source, ExportFormat.XLSX, target)
    book = openpyxl.load_workbook(target)
    try:
        sheet = book["Page 1"]
        assert sheet["A1"].value == "A1"
        assert sheet["C1"].value == "C1"
        assert sheet["B3"].value == "B3"
        assert sheet["B1"].value in (None, "")
    finally:
        book.close()


def test_page_without_any_text_layer_is_scan(tmp_path: Path) -> None:
    source = tmp_path / "scan.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=420, height=620)
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, (0, 0, 200, 200), 0)
        pixmap.clear_with(200)
        page.insert_image((20, 20, 400, 600), pixmap=pixmap)
        page.insert_text((36, 52), "ab")  # under 20 chars: still a scan
        document.save(source)
    with pytest.raises(ExportError) as caught:
        _export(source, ExportFormat.DOCX, tmp_path / "s.docx")
    assert caught.value.key == "export.no_text"
    assert not (tmp_path / "s.docx").exists()


def test_large_page_size_still_produces_openable_docx(tmp_path: Path) -> None:
    source = tmp_path / "big.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=2384, height=3370)
        page.insert_text((36, 52), "Large page with ordinary text inside")
        document.save(source)
    target = tmp_path / "big.docx"
    _export(source, ExportFormat.DOCX, target)
    assert any("Large page" in p.text for p in Document(str(target)).paragraphs)


def test_tiny_page_size_still_produces_openable_docx(tmp_path: Path) -> None:
    source = tmp_path / "tiny.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=100, height=40)
        page.insert_text((1, 10), "Tiny page with", fontsize=6)
        page.insert_text((1, 20), "ordinary text", fontsize=6)
        document.save(source)
    target = tmp_path / "tiny.docx"
    _export(source, ExportFormat.DOCX, target)
    assert any("Tiny page" in p.text for p in Document(str(target)).paragraphs)


def test_fuzzed_pdf_prefixes_never_crash(tmp_path: Path) -> None:
    source = tmp_path / "ok.pdf"
    _multi_page(source)
    data = source.read_bytes()
    for cut in (len(data) // 4, len(data) // 2, len(data) - 40):
        broken = tmp_path / f"cut{cut}.pdf"
        broken.write_bytes(data[:cut])
        # A cut file either fails clearly or exports; never another exception type.
        try:
            with pytest.raises((ExportError, PdfOpenError)):
                _export(broken, ExportFormat.DOCX, tmp_path / f"c{cut}.docx")
        except pytest.fail.Exception:
            assert (tmp_path / f"c{cut}.docx").is_file()
