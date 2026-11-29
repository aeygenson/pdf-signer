from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from typing import Final

import pymupdf
import pytest

from pdf_signer.core.bake import bake
from pdf_signer.core.convert import ConvertError, convert_to_pdf
from pdf_signer.core.converter_find import Converter, find_converter
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.save import default_save_name, save_pdf
from pdf_signer.core.share.runner import TreeOutcome, TreeResult, run_tree
from pdf_signer.library.imaging import make_png

_WORD: Final = "Договор"
_FODT: Final = f"""<?xml version="1.0" encoding="UTF-8"?>
<office:document
 xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 office:mimetype="application/vnd.oasis.opendocument.text" office:version="1.3">
 <office:body><office:text><text:p>{_WORD} для подписи</text:p></office:text></office:body>
</office:document>
"""


@pytest.fixture
def libreoffice() -> Converter:
    converter = find_converter()
    if converter is None:
        pytest.skip("LibreOffice (soffice) is required for real Writer conversion")
    return converter


def _make_document(converter: Converter, workspace: Path, extension: str) -> Path:
    source = workspace / "fixture.fodt"
    source.write_text(_FODT, encoding="utf-8")
    profile = (workspace / "fixture-profile").as_uri()
    args = [
        f"-env:UserInstallation={profile}",
        "--headless",
        "--convert-to",
        extension,
        "--outdir",
        str(workspace),
        str(source),
    ]
    assert run_tree(converter.argv(args, workspace), timeout=30) == TreeResult(
        TreeOutcome.DONE, 0
    )
    fixture = source.with_suffix(f".{extension}")
    target = workspace / f"Подписать 'копию'.{extension}"
    return fixture.rename(target)


@pytest.mark.parametrize("extension", ["docx", "odt", "doc", "rtf"])
def test_real_writer_conversion_can_be_searched_and_signed(
    extension: str, tmp_path: Path, libreoffice: Converter
) -> None:
    source = _make_document(libreoffice, tmp_path, extension)
    original = source.read_bytes()
    before = set(tmp_path.iterdir())
    data = convert_to_pdf(source, converter=libreoffice)
    assert set(tmp_path.iterdir()) == before
    assert source.read_bytes() == original
    document = PdfDocument.from_converted(data, source)
    try:
        assert document.search(_WORD)
        signature = make_png(bytes([255, 0]) * 300, 600, 1, (5, 23, 70))
        overlay = OverlayItem(
            1, Kind.SIGNATURE, 0, (90, 150, 210, 210), image="signature"
        )
        target = default_save_name(document)
        assert target == source.with_name(f"{source.stem}_signed.pdf")
        signed = bake(document, [overlay], images={"signature": signature})
        save_pdf(signed, target, source=source, expected_pages=1, overwrite=False)
    finally:
        document.close()
    with pymupdf.open(target) as saved:
        assert saved[0].search_for(_WORD)
        assert saved[0].get_images()
    assert source.read_bytes() == original


@pytest.mark.parametrize("extension", ["doc", "docx", "odt"])
def test_real_writer_accepts_rtf_with_another_office_extension(
    extension: str, tmp_path: Path, libreoffice: Converter
) -> None:
    source = tmp_path / f"writer document.{extension}"
    source.write_bytes(rb"{\rtf1\ansi Hello world}")
    data = convert_to_pdf(source, converter=libreoffice)
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        assert pdf[0].search_for("Hello world")


@pytest.mark.parametrize("extension", ["docx", "odt", "doc", "rtf"])
def test_real_writer_rejects_plain_text_mislabeled_as_an_office_file(
    extension: str, tmp_path: Path, libreoffice: Converter
) -> None:
    source = tmp_path / f"corrupt.{extension}"
    source.write_bytes(b"not an office document")
    with pytest.raises(ConvertError, match=r"^convert\.failed$"):
        convert_to_pdf(source, converter=libreoffice)


def test_real_conversion_leaves_another_libreoffice_session_running(
    tmp_path: Path, libreoffice: Converter
) -> None:
    source = _make_document(libreoffice, tmp_path, "docx")
    other_source = tmp_path / "other.docx"
    other_source.write_bytes(source.read_bytes())
    profile = tmp_path / "other-profile"
    args = [
        f"-env:UserInstallation={profile.as_uri()}",
        "--headless",
        "--norestore",
        f"--accept=pipe,name={tmp_path.name};urp;StarOffice.ComponentContext",
        str(other_source),
    ]
    cancel = Event()
    lock = tmp_path / ".~lock.other.docx#"
    with ThreadPoolExecutor(max_workers=1) as pool:
        other = pool.submit(
            run_tree,
            libreoffice.argv(args, tmp_path),
            timeout=45,
            cancel=cancel,
        )
        try:
            deadline = monotonic() + 10
            while not lock.is_file() and not other.done() and monotonic() < deadline:
                sleep(0.05)
            assert lock.is_file()
            assert not other.done()
            assert convert_to_pdf(source, converter=libreoffice)
            assert not other.done()
            assert lock.is_file()
            assert not (tmp_path / f".~lock.{source.name}#").exists()
        finally:
            cancel.set()
        assert other.result(timeout=3).outcome == TreeOutcome.CANCELLED
