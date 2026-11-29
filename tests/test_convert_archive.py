from pathlib import Path
from zipfile import ZipFile

import pytest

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


def test_writer_archive_accepts_odf_text_template(tmp_path: Path) -> None:
    source = tmp_path / "template.doc"
    with ZipFile(source, "w") as archive:
        archive.writestr("mimetype", "application/vnd.oasis.opendocument.text-template")
    assert is_writer_archive(source)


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
