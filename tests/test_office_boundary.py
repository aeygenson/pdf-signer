import subprocess
from pathlib import Path
from unittest.mock import Mock
from zipfile import ZipFile

import pytest
from conftest import PdfFactory
from test_office_scripts import _write_word_zip

from pdf_signer.core import convert
from pdf_signer.core.convert import ConvertError
from pdf_signer.core.converter_find import Converter
from pdf_signer.core.office import libreoffice, word_windows
from pdf_signer.core.platform import HostOs
from pdf_signer.core.share import runner


class _PolicyDeniedError(PermissionError):
    winerror = 1260


@pytest.mark.parametrize(
    ("output", "code", "fallback"),
    [
        (b"", None, True),
        (b"", 0xC0000361, True),
        (b"", 1, False),
        (b"PDFSIGNER:started\n", 0xC0000361, False),
        (b"PDFSIGNER:started\nPDFSIGNER:failed\n", 0, False),
    ],
)
def test_windows_word_fallback_requires_verified_startup_denial(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    pdf_factory: PdfFactory,
    output: bytes,
    code: int | None,
    *,
    fallback: bool,
) -> None:
    source = tmp_path / "source.docx"
    _write_word_zip(source)
    pdf = pdf_factory(count=1).read_bytes()
    word = word_windows.WordWindowsConverter(
        tmp_path / "powershell.exe", tmp_path / "taskkill.exe"
    )
    office = libreoffice.LibreOfficeConverter(Converter(str(tmp_path / "soffice.com")))
    monkeypatch.setattr(convert, "find_converters", lambda _suffix: [word, office])
    monkeypatch.setattr(libreoffice, "current_os", lambda: HostOs.WINDOWS)
    monkeypatch.setattr(runner, "current_os", lambda: HostOs.WINDOWS)
    monkeypatch.setattr(runner, "WindowsJob", Mock())

    def start_word(_argv: list[str], *, stdout: int, **_kwargs: object) -> Mock:
        if code is None:
            raise _PolicyDeniedError
        with open(stdout, "wb", closefd=False) as stream:
            stream.write(output)
        return Mock(poll=Mock(return_value=code))

    monkeypatch.setattr(subprocess, "Popen", start_word)

    def export(argv: list[str], **_kwargs: object) -> runner.TreeResult:
        outdir = Path(argv[argv.index("--outdir") + 1])
        (outdir / "source.pdf").write_bytes(pdf)
        return runner.TreeResult(runner.TreeOutcome.DONE, 0)

    export_pdf = Mock(side_effect=export)
    monkeypatch.setattr(libreoffice, "run_tree", export_pdf)
    if fallback:
        assert convert.convert_to_pdf(source) == pdf
        export_pdf.assert_called_once()
    else:
        with pytest.raises(ConvertError, match=r"convert\.failed"):
            convert.convert_to_pdf(source)
        export_pdf.assert_not_called()


def test_zip_candidate_exactly_at_limit_is_copied_and_one_more_byte_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(convert, "ZIP_PACKAGE_LIMIT", 10)
    exact = tmp_path / "exact.docx"
    exact.write_bytes(b"PK" + b"x" * 8)
    copy = tmp_path / "copy"
    convert._copy_source(exact, copy)
    assert copy.read_bytes() == exact.read_bytes()
    over = tmp_path / "over.docx"
    over.write_bytes(b"PK" + b"x" * 9)
    with pytest.raises(ConvertError, match=r"convert\.failed"):
        convert._copy_source(over, tmp_path / "copy2")
    assert not (tmp_path / "copy2").exists()


def test_prefixed_zip_with_legacy_suffix_is_refused_before_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "writer.doc"
    package = tmp_path / "package.docx"
    _write_word_zip(package)
    source.write_bytes(b"legacy suffix and a preamble")
    with ZipFile(package) as original, ZipFile(source, "a") as archive:
        for name in original.namelist():
            archive.writestr(name, original.read(name))
    assert convert._has_office_format(source)
    monkeypatch.setattr(convert, "ZIP_PACKAGE_LIMIT", 32)
    target = tmp_path / "copy"

    with pytest.raises(ConvertError, match=r"convert\.failed"):
        convert._copy_source(source, target)

    assert not target.exists()
