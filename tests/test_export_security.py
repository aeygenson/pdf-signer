import shutil
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from typing import IO, BinaryIO, Literal
from zipfile import ZipFile, ZipInfo

import openpyxl.worksheet._writer as worksheet_writer  # type: ignore[import-untyped]  # PY-TYPE-4: No openpyxl type marker.
import pymupdf
import pytest

from pdf_signer.core import fsutil
from pdf_signer.core.export import (
    ExportError,
    ExportFormat,
    Guard,
    build_export,
    extract,
)
from pdf_signer.core.export.model import (
    ExportContent,
    ExportJob,
    PageContent,
    TableBlock,
)
from pdf_signer.core.export.write_xlsx import build_xlsx
from pdf_signer.core.export.writer import write_export


def _table_content() -> ExportContent:
    page = PageContent(200, 200, (TableBlock((("Private cell",),)),))
    return ExportContent((page,), 0, 0)


def test_private_export_uses_windows_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "export.ods"
    stage = tmp_path / "protected.tmp"
    stages = []

    def create(directory: Path) -> tuple[Path, BinaryIO]:
        assert directory == tmp_path
        stages.append(stage)
        return stage, stage.open("xb")

    monkeypatch.setattr(fsutil, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(fsutil, "create_export_stage", create)
    result = build_export(
        _table_content(), ExportFormat.ODS, "Page {n}", Guard(Event())
    )
    write_export(result, ExportFormat.ODS, target, private=True)
    assert stages == [stage]
    assert not stage.exists()
    assert target.read_bytes() == result.data


@pytest.mark.skipif(sys.platform != "win32", reason="Windows DACL integration")
def test_private_export_replacement_blocks_inheritance(tmp_path: Path) -> None:
    icacls = shutil.which("icacls")
    assert icacls is not None
    subprocess.run(  # noqa: S603  # PY-SEC-2: Resolved OS tool and separate arguments.
        [icacls, str(tmp_path), "/grant", "*S-1-1-0:(OI)(CI)(IO)R"],
        capture_output=True,
        check=True,
        timeout=10,
    )
    target = tmp_path / "export.ods"
    result = build_export(
        _table_content(), ExportFormat.ODS, "Page {n}", Guard(Event())
    )
    for _ in range(2):
        write_export(result, ExportFormat.ODS, target, private=True)
        acl = subprocess.run(  # noqa: S603  # PY-SEC-2: Resolved OS tool and separate arguments.
            [icacls, str(target)], capture_output=True, check=True, timeout=10
        ).stdout
        assert b"(I)" not in acl
        assert b":(F)" in acl


def test_xlsx_zip_failure_leaves_no_worksheet_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stage = tmp_path / "sheet.xml"
    original_open = ZipFile.open

    def temporary() -> str:
        stage.touch()
        return str(stage)

    @contextmanager
    def fail_member(
        archive: ZipFile,
        name: str | ZipInfo,
        mode: Literal["r", "w"] = "r",
        pwd: bytes | None = None,
        *,
        force_zip64: bool = False,
    ) -> Iterator[IO[bytes]]:
        with original_open(archive, name, mode, pwd, force_zip64=force_zip64) as stream:
            yield stream
            if getattr(name, "filename", name) == "xl/worksheets/sheet1.xml":
                raise OSError("worksheet ZIP write failed")

    monkeypatch.setattr(worksheet_writer, "create_temporary_file", temporary)
    monkeypatch.setattr(ZipFile, "open", fail_member)
    with pytest.raises(OSError, match="worksheet ZIP write failed"):
        build_xlsx(_table_content(), "Page {n}")
    assert not stage.exists()


def test_grid_budget_refuses_before_table_detection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((40, 60), "Text for the grid budget")
        shape = page.new_shape()
        for position in range(30, 110, 10):
            shape.draw_line((30, position), (100, position))
            shape.draw_line((position, 30), (position, 100))
        shape.finish()
        shape.commit()
        job = ExportJob(
            pdf.tobytes(),
            (),
            had_whiteouts=False,
            fmt=ExportFormat.XLSX,
            sheet_prefix="Page {n}",
        )

    def unexpected_detection(_page: pymupdf.Page, **_options: object) -> None:
        pytest.fail("Grid reached table detection")

    monkeypatch.setattr(extract, "_MAX_TABLE_CANDIDATES", 32, raising=False)
    monkeypatch.setattr(pymupdf.Page, "find_tables", unexpected_detection)
    extractor = extract.Extractor(job, Guard(Event()))
    try:
        with pytest.raises(ExportError, match=r"export\.too_large"):
            extractor.step()
    finally:
        extractor.close()
