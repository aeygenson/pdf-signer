import os
from io import BytesIO
from pathlib import Path
from threading import Event, current_thread, main_thread
from xml.etree import ElementTree
from zipfile import ZIP_STORED, ZipFile

import openpyxl  # type: ignore[import-untyped]  # PY-TYPE-4: No openpyxl type marker.
import pytest
from docx import Document
from PIL import Image
from PySide6.QtCore import QThreadPool
from pytestqt.qtbot import QtBot

from pdf_signer.core.export import (
    ExportCancelled,
    ExportContent,
    ExportError,
    ExportFormat,
    ExportResult,
    Guard,
    build_export,
    write_export,
)
from pdf_signer.core.export.model import (
    ImageBlock,
    PageContent,
    Paragraph,
    Run,
    TableBlock,
)
from pdf_signer.ui import export_worker

_VALUES = ("=1+1", "@SUM(A1)", "+cmd", "-2", '<&"')
_NAMESPACES = {
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0",
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
}


@pytest.fixture
def export_content() -> ExportContent:
    with BytesIO() as image:
        Image.new("RGBA", (4, 4), (40, 60, 255, 100)).save(image, format="PNG")
        blocks = (
            Paragraph(
                (
                    Run("First\x00", bold=True, italic=False, size=12),
                    Run(" paragraph", bold=False, italic=True, size=12),
                )
            ),
            ImageBlock(image.getvalue(), "png", 4, 4),
            Paragraph(
                (Run("Second\ud800 paragraph", bold=False, italic=False, size=10),)
            ),
            TableBlock((_VALUES, _VALUES)),
        )
    return ExportContent((PageContent(612, 792, blocks),), 0, 0)


@pytest.fixture(params=list(ExportFormat))
def exported(
    request: pytest.FixtureRequest, export_content: ExportContent, tmp_path: Path
) -> tuple[ExportFormat, Path]:
    fmt = ExportFormat(request.param)
    target = tmp_path / f"result.{fmt}"
    result = build_export(export_content, fmt, 'Page <&" {n}', Guard(Event()))
    write_export(result, fmt, target, private=False)
    return fmt, target


def _assert_odf(fmt: ExportFormat, path: Path) -> None:
    with ZipFile(path) as package:
        first, *_ = package.infolist()
        assert first.filename == "mimetype"
        assert first.compress_type == ZIP_STORED
        root = ElementTree.fromstring(package.read("content.xml"))  # noqa: S314  # PY-SEC-4: Writer-generated XML is trusted here.
        rows = root.findall(".//table:table-row", _NAMESPACES)
        for row in rows:
            assert (
                tuple(cell.text for cell in row.findall(".//text:p", _NAMESPACES))
                == _VALUES
            )
            assert all(
                cell.attrib[f"{{{_NAMESPACES['office']}}}value-type"] == "string"
                for cell in row
            )
        assert len(rows) == 2
        if fmt is ExportFormat.ODT:
            assert root.find(".//draw:image", _NAMESPACES) is not None
            assert "Pictures/image1.png" in package.namelist()
            texts = root.findall("./office:body/office:text/text:p", _NAMESPACES)
            assert [item.text for item in texts if item.text] == [
                "First paragraph",
                "Second paragraph",
            ]
        else:
            table = root.find(".//table:table", _NAMESPACES)
            assert table is not None
            assert table.attrib[f"{{{_NAMESPACES['table']}}}name"] == 'Page <&" 1'


def test_writer_read_back(exported: tuple[ExportFormat, Path]) -> None:
    fmt, path = exported
    if fmt is ExportFormat.DOCX:
        document = Document(str(path))
        assert [item.text for item in document.paragraphs if item.text] == [
            "First paragraph",
            "Second paragraph",
        ]
        assert len(document.inline_shapes) == 1
        assert [
            tuple(cell.text for cell in row.cells) for row in document.tables[0].rows
        ] == [
            _VALUES,
            _VALUES,
        ]
    elif fmt is ExportFormat.XLSX:
        workbook = openpyxl.load_workbook(path)
        assert workbook.sheetnames == ['Page <&" 1']
        assert [tuple(cell.value for cell in row) for row in workbook.active.rows] == [
            _VALUES,
            _VALUES,
        ]
        assert {cell.data_type for row in workbook.active.rows for cell in row} == {"s"}
        workbook.close()
    else:
        _assert_odf(fmt, path)


def test_cancel_before_build(export_content: ExportContent) -> None:
    cancel = Event()
    cancel.set()
    with pytest.raises(ExportCancelled):
        build_export(export_content, ExportFormat.ODT, "Page {n}", Guard(cancel))


@pytest.mark.parametrize("operation", ["replace", "fsync"])
def test_atomic_write_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    export_content: ExportContent,
    operation: str,
) -> None:
    target = tmp_path / "output.odt"
    target.write_bytes(b"previous")
    result = build_export(export_content, ExportFormat.ODT, "Page {n}", Guard(Event()))

    def reject(*_args: object) -> None:
        raise OSError("staged output failure")

    monkeypatch.setattr(os, operation, reject)
    with pytest.raises(ExportError, match=r"export\.write_failed"):
        write_export(result, ExportFormat.ODT, target, private=False)
    assert list(tmp_path.iterdir()) == [target]
    assert target.read_bytes() == b"previous"


def test_verify_failure_preserves_target(tmp_path: Path) -> None:
    target = tmp_path / "output.odt"
    target.write_bytes(b"previous")
    with pytest.raises(ExportError, match=r"export\.failed"):
        write_export(
            ExportResult(b"bad ZIP", 0, 0), ExportFormat.ODT, target, private=False
        )
    assert list(tmp_path.iterdir()) == [target]
    assert target.read_bytes() == b"previous"


@pytest.mark.parametrize("cancel_after_build", [False, True])
def test_worker_builds_off_main_thread_and_checks_cancel(
    qtbot: QtBot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    export_content: ExportContent,
    *,
    cancel_after_build: bool,
) -> None:
    target = tmp_path / "worker.docx"
    worker_threads = []
    cancel = Event()

    def build_and_maybe_cancel(
        content: ExportContent, fmt: ExportFormat, sheet_prefix: str, guard: Guard
    ) -> ExportResult:
        worker_threads.append(current_thread())
        result = build_export(content, fmt, sheet_prefix, guard)
        if cancel_after_build:
            cancel.set()
        return result

    monkeypatch.setattr(export_worker, "build_export", build_and_maybe_cancel)
    pool = QThreadPool()
    worker = export_worker.ExportWriteWorker(
        export_content,
        export_worker.ExportTarget(
            target, ExportFormat.DOCX, "Page {n}", private=False
        ),
        Guard(cancel),
    )
    with qtbot.waitSignal(worker.signals.done, timeout=5000) as received:
        pool.start(worker)
    assert pool.waitForDone(5000)
    assert len(worker_threads) == 1
    assert worker_threads[0] is not main_thread()
    assert received.args is not None
    outcome = received.args[0]
    assert isinstance(outcome, export_worker.ExportOutcome)
    assert outcome.error_key is None
    assert outcome.cancelled is cancel_after_build
    assert target.exists() is (not cancel_after_build)
