from pathlib import Path
from struct import pack_into
from zipfile import ZIP_DEFLATED, ZIP_LZMA, ZIP_STORED, ZipFile

import pytest

from pdf_signer.core import convert_archive
from pdf_signer.core.convert_archive import is_writer_archive


@pytest.mark.parametrize(
    "content_type",
    [
        "openxmlformats-officedocument.wordprocessingml.document.main+xml",
        "openxmlformats-officedocument.wordprocessingml.template.main+xml",
        "ms-word.document.macroEnabled.main+xml",
        "ms-word.template.macroEnabledTemplate.main+xml",
    ],
)
def test_word_archive_accepts_supported_main_part_types(
    content_type: str, tmp_path: Path
) -> None:
    source = tmp_path / "document.odt"
    manifest = (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        f'<Override PartName="/word/document.xml" ContentType="application/vnd.{content_type}"/>'
        "</Types>"
    )
    with ZipFile(source, "w") as archive:
        archive.writestr("[Content_Types].xml", manifest)
        archive.writestr("word/document.xml", "<document/>")
    assert is_writer_archive(source)


@pytest.mark.parametrize("method", [ZIP_STORED, ZIP_DEFLATED])
def test_writer_archive_accepts_odf_text_template(method: int, tmp_path: Path) -> None:
    source = tmp_path / "template.doc"
    with ZipFile(source, "w", compression=method) as archive:
        archive.writestr("mimetype", "application/vnd.oasis.opendocument.text-template")
    assert is_writer_archive(source)


def test_writer_archive_rejects_lzma_metadata(tmp_path: Path) -> None:
    source = tmp_path / "document.odt"
    with ZipFile(source, "w", compression=ZIP_LZMA) as archive:
        archive.writestr("mimetype", "application/vnd.oasis.opendocument.text")
    assert not is_writer_archive(source)


def test_writer_archive_rejects_encrypted_entry(tmp_path: Path) -> None:
    source = tmp_path / "document.odt"
    with ZipFile(source, "w") as archive:
        archive.writestr("mimetype", "application/vnd.oasis.opendocument.text")
        archive.writestr("content.xml", "<document/>")
    data = bytearray(source.read_bytes())
    central_header = data.rindex(b"PK\x01\x02")
    pack_into("<H", data, central_header + 8, 1)
    source.write_bytes(data)
    assert not is_writer_archive(source)


@pytest.mark.parametrize(
    "invalid_prefix", ["<!DOCTYPE Types>", " " * (1024 * 1024)], ids=["dtd", "oversize"]
)
def test_word_archive_rejects_dtds_and_oversize_manifests(
    invalid_prefix: str, tmp_path: Path
) -> None:
    source = tmp_path / "document.docx"
    manifest = (
        f'{invalid_prefix}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.'
        'openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'
    )
    with ZipFile(source, "w") as archive:
        archive.writestr("[Content_Types].xml", manifest)
        archive.writestr("word/document.xml", "<document/>")
    assert not is_writer_archive(source)


@pytest.mark.parametrize("bound", ["size", "count"])
def test_writer_rejects_oversize_zip_before_constructing_zipfile(
    bound: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "large.docx"
    with ZipFile(source, "w") as archive:
        archive.writestr("mimetype", "application/vnd.oasis.opendocument.text")
    if bound == "count":
        data = bytearray(source.read_bytes())
        pack_into("<HH", data, len(data) - 14, 3000, 3000)
        source.write_bytes(data)
    else:
        monkeypatch.setattr(convert_archive, "ZIP_PACKAGE_LIMIT", 22)

    def unexpected_zipfile(_source: object) -> None:
        pytest.fail("ZipFile constructed before directory bounds were checked")

    monkeypatch.setattr(convert_archive, "ZipFile", unexpected_zipfile)
    assert not is_writer_archive(source)
