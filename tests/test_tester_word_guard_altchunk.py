"""Word guard: content parts that Word merges without the scanner seeing them."""

import io
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from pdf_signer.core.office.word_guard import word_link_risk

_AFCHUNK = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/aFChunk"


def _package(path: Path, parts: dict[str, bytes | str]) -> None:
    base: dict[str, bytes | str] = {
        "[Content_Types].xml": "<Types/>",
        "_rels/.rels": "<Relationships/>",
        "word/document.xml": "<document/>",
    }
    with ZipFile(path, "w", ZIP_DEFLATED) as package:
        for name, data in {**base, **parts}.items():
            package.writestr(name, data)


def _inner_docx_with_field() -> bytes:
    stream = io.BytesIO()
    with ZipFile(stream, "w") as inner:
        inner.writestr("word/document.xml", '<w:fldSimple xmlns:w="urn:w"/>')
    return stream.getvalue()


@pytest.mark.parametrize(
    "parts",
    [
        {
            "word/_rels/document.xml.rels": f'<Relationship Type="{_AFCHUNK}" Target="afchunk.docx"/>',
            "word/afchunk.docx": _inner_docx_with_field(),
        },
        {
            "word/_rels/document.xml.rels": f'<Relationship Type="{_AFCHUNK}" Target="afchunk.htm"/>',
            "word/afchunk.htm": '<img src="http://remote.invalid/x.png">',
        },
        {"word/document.xml": '<w:document xmlns:w="urn:w"><w:altChunk/></w:document>'},
    ],
    ids=["embedded-docx", "html-chunk", "altchunk-element"],
)
def test_altchunk_content_is_treated_as_link_risk(
    tmp_path: Path, parts: dict[str, bytes | str]
) -> None:
    source = tmp_path / "Договор.docx"
    _package(source, parts)
    assert word_link_risk(source)
