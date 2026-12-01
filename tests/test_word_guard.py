from pathlib import Path
from struct import pack_into
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from pdf_signer.core.office import word_guard
from pdf_signer.core.office.word_guard import word_link_risk

_HYPERLINK = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
)


@pytest.mark.parametrize(
    ("part", "xml", "risk"),
    [
        (
            "word/_rels/document.xml.rels",
            f'<Relationship Type="{_HYPERLINK}" TargetMode="External"/>',
            False,
        ),
        (
            "word/_rels/document.xml.rels",
            '<Relationship Type="oleObject" TargetMode="External"/>',
            True,
        ),
        (
            "word/_rels/settings.xml.rels",
            '<Relationship Type="attachedTemplate" TargetMode="External"/>',
            True,
        ),
        (
            "word/header1.xml",
            '<o:OLEObject xmlns:o="urn:schemas-microsoft-com:office:office" Type="Link"/>',
            True,
        ),
        (
            "word/header1.xml",
            '<w:instrText xmlns:w="urn:word"> INCLUDEPICTURE </w:instrText>',
            True,
        ),
        ("word/document.xml", '<w:fldSimple xmlns:w="urn:word" w:instr="PAGE"/>', True),
        ("word/settings.xml", '<w:updateFields xmlns:w="urn:word"/>', True),
        ("word/settings.xml", "<broken>", True),
        (
            "word/settings.xml",
            '<?xml version="1.0" encoding="unknown-encoding"?><settings/>',
            True,
        ),
        ("word/settings.xml", '<!DOCTYPE test SYSTEM "file:///private"><test/>', True),
        (
            "[Content_Types].xml",
            '<Override PartName="/word/renamed.part" ContentType="application/xml"/>',
            True,
        ),
    ],
    ids=[
        "external-hyperlink",
        "external-ole",
        "external-template",
        "linked-ole",
        "include-picture-field",
        "simple-field",
        "update-fields",
        "malformed-xml",
        "unknown-encoding",
        "external-doctype",
        "renamed-part",
    ],
)
def test_word_link_risk_scans_ooxml_parts(
    tmp_path: Path, part: str, xml: str, *, risk: bool
) -> None:
    source = tmp_path / "Договор's copy.docx"
    _write_package(source, {part: xml})
    assert word_link_risk(source) is risk


@pytest.mark.parametrize("suffix", [".doc", ".rtf", ".dot", ".odt"])
def test_word_link_risk_rejects_unscannable_formats(
    tmp_path: Path, suffix: str
) -> None:
    source = tmp_path / f"document{suffix}"
    _write_package(source, {})
    assert word_link_risk(source)


def test_word_link_risk_rejects_corrupt_zip(tmp_path: Path) -> None:
    source = tmp_path / "broken.docx"
    source.write_bytes(b"PK\x03\x04")
    assert word_link_risk(source)


def test_word_link_risk_rejects_unknown_zip_version(tmp_path: Path) -> None:
    source = tmp_path / "future-zip.docx"
    _write_package(source, {})
    content = bytearray(source.read_bytes())
    first_entry = content.index(b"PK\x01\x02")
    # The central directory stores the minimum extractor version at offset 6.
    content[first_entry + 6] = 255
    source.write_bytes(content)
    assert word_link_risk(source)


def test_word_link_risk_rejects_oversized_xml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "large.docm"
    _write_package(source, {"word/header1.xml": "<part>" + "x" * 128 + "</part>"})
    monkeypatch.setattr(word_guard, "_XML_LIMIT", 128)
    assert word_link_risk(source)


@pytest.mark.parametrize("check", ["count", "forged_count", "bytes"])
def test_word_link_risk_bounds_directory_before_zipfile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, check: str
) -> None:
    source = tmp_path / "large.dotx"
    _write_package(source, {"word/header1.xml": "<part/>"})
    monkeypatch.setattr(word_guard, "_ENTRY_LIMIT", 3)
    if check == "forged_count":
        content = bytearray(source.read_bytes())
        end = content.rindex(b"PK\x05\x06")
        pack_into("<HH", content, end + 8, 3, 3)
        source.write_bytes(content)
    elif check == "bytes":
        monkeypatch.setattr(word_guard, "_ENTRY_LIMIT", 4)
        monkeypatch.setattr(word_guard, "_DIRECTORY_LIMIT", 128)

    def unexpected_zipfile(_stream: object) -> None:
        pytest.fail("ZipFile initialized before directory validation")

    monkeypatch.setattr(word_guard, "ZipFile", unexpected_zipfile)
    assert word_link_risk(source)


def _write_package(source: Path, overrides: dict[str, str]) -> None:
    entries = {
        "[Content_Types].xml": "<Types/>",
        "_rels/.rels": "<Relationships/>",
        "word/document.xml": "<document/>",
        **overrides,
    }
    with ZipFile(source, "w", compression=ZIP_DEFLATED) as package:
        for part, xml in entries.items():
            package.writestr(part, xml)
