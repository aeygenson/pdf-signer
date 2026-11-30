"""Screen private OOXML copies before opening them in Word."""

import zlib
from pathlib import Path
from struct import Struct
from typing import BinaryIO, Final
from xml.parsers import expat
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile, ZipInfo

WORD_SUFFIXES: Final = frozenset({".docx", ".docm", ".dotx"})
_PACKAGE_LIMIT: Final = 64 * 1024 * 1024
_XML_LIMIT: Final = 8 * 1024 * 1024
_ENTRY_LIMIT: Final = 2048
_DIRECTORY_LIMIT: Final = 2 * 1024 * 1024
_ZIP_END: Final = Struct("<4s4H2IH")
_ZIP_END_MAGIC: Final = b"PK\x05\x06"
_CENTRAL_HEADER_SIZE: Final = 46
_MEMBER_LENGTHS: Final = Struct("<3H")
_XML_SUFFIXES: Final = (".xml", ".rels", ".vml")
_HYPERLINK_TYPES: Final = frozenset(
    {
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        "http://purl.oclc.org/ooxml/officeDocument/relationships/hyperlink",
    }
)
_FIELD_ELEMENTS: Final = frozenset(
    {"fldChar", "instrText", "delInstrText", "fldSimple", "updateFields"}
)


class _LinkRiskError(ValueError):
    """Stop scanning when a part cannot safely be passed to Word."""


def _reject_dtd(
    _name: str, _system_id: str | None, _public_id: str | None, _internal: int
) -> None:
    raise _LinkRiskError("DTD")


def _check_element(name: str, attributes: dict[str, str]) -> None:
    local = name.rsplit(" ", 1)[-1]
    if local in _FIELD_ELEMENTS:
        raise _LinkRiskError("field")
    if local == "altChunk":
        raise _LinkRiskError("alternate content import")
    if local == "Relationship":
        relationship_type = attributes.get("Type", "")
        # Word imports these targets, which can contain content beyond the XML scan.
        if relationship_type.rsplit("/", 1)[-1].casefold() == "afchunk":
            raise _LinkRiskError("alternate content relationship")
        if (
            attributes.get("TargetMode") == "External"
            and relationship_type not in _HYPERLINK_TYPES
        ):
            raise _LinkRiskError("external relationship")
    if local.lower() == "oleobject" and any(
        key.rsplit(" ", 1)[-1].lower() == "type" and value.lower() == "link"
        for key, value in attributes.items()
    ):
        raise _LinkRiskError("linked object")


def _check_content_type(name: str, attributes: dict[str, str]) -> None:
    _check_element(name, attributes)
    local = name.rsplit(" ", 1)[-1]
    content_type = attributes.get("ContentType", "").lower()
    if "xml" not in content_type and "vml" not in content_type:
        return
    if local == "Override":
        part = attributes.get("PartName", "").lower()
    elif local == "Default":
        part = "." + attributes.get("Extension", "").lower()
    else:
        return
    # A renamed XML part could otherwise evade the member scan below.
    if not part.endswith(_XML_SUFFIXES) or "%" in part:
        raise _LinkRiskError("nonstandard XML part name")


def _scan_xml(package: ZipFile, entry: ZipInfo) -> None:
    if entry.file_size > _XML_LIMIT:
        raise _LinkRiskError("oversized XML")
    parser = expat.ParserCreate(namespace_separator=" ")
    parser.StartDoctypeDeclHandler = _reject_dtd
    parser.StartElementHandler = (
        _check_content_type
        if entry.filename.casefold() == "[content_types].xml"
        else _check_element
    )
    with package.open(entry) as stream:
        parser.Parse(stream.read(_XML_LIMIT + 1), True)  # noqa: FBT003  # PY-DEF-3: Expat takes the final-input flag positionally.


def _scan_package(package: ZipFile) -> bool:
    entries = package.infolist()
    if len(entries) > _ENTRY_LIMIT:
        return True
    if sum(entry.file_size for entry in entries) > _PACKAGE_LIMIT:
        return True
    names = {entry.filename.casefold() for entry in entries}
    if len(names) != len(entries) or not {
        "[content_types].xml",
        "_rels/.rels",
        "word/document.xml",
    }.issubset(names):
        return True
    for entry in entries:
        if entry.flag_bits & 1 or entry.compress_type not in {ZIP_STORED, ZIP_DEFLATED}:
            return True
        # Word and ZipFile can resolve noncanonical part names differently.
        if (
            entry.filename != entry.orig_filename
            or any(character in entry.filename for character in ("%", "\\", ":"))
            or any(
                segment in {"", ".", ".."}
                for segment in entry.filename.rstrip("/").split("/")
            )
        ):
            return True
        if entry.filename.lower().endswith(_XML_SUFFIXES):
            _scan_xml(package, entry)
    return package.testzip() is not None


def _directory_entries_fit(stream: BinaryIO, offset: int, end: int, count: int) -> bool:
    # The EOCD count alone is advisory. Walk the headers without allocating entries.
    for _ in range(count):
        if offset + _CENTRAL_HEADER_SIZE > end:
            return False
        stream.seek(offset)
        header = stream.read(_CENTRAL_HEADER_SIZE)
        if len(header) != _CENTRAL_HEADER_SIZE or not header.startswith(b"PK\x01\x02"):
            return False
        offset += _CENTRAL_HEADER_SIZE + sum(_MEMBER_LENGTHS.unpack_from(header, 28))
    return offset == end


def _bounded_directory(stream: BinaryIO) -> bool:
    size = stream.seek(0, 2)
    if not _ZIP_END.size <= size <= _PACKAGE_LIMIT:
        return False
    start = max(0, size - (_ZIP_END.size + 65535))
    stream.seek(start)
    tail = stream.read(size - start)
    index = tail.rfind(_ZIP_END_MAGIC)
    if index < 0 or index + _ZIP_END.size > len(tail):
        return False
    _, disk, directory_disk, disk_count, count, length, offset, comment = (
        _ZIP_END.unpack_from(tail, index)
    )
    end = start + index
    if (
        disk
        or directory_disk
        or disk_count != count
        or count > _ENTRY_LIMIT
        or length > _DIRECTORY_LIMIT
        or offset + length != end
        or end + _ZIP_END.size + comment != size
    ):
        return False
    # ZIP64 can override the bounded classic directory metadata during ZipFile parsing.
    if end >= 20:
        stream.seek(end - 20)
        if stream.read(4) == b"PK\x06\x07":
            return False
    return _directory_entries_fit(stream, offset, end, count)


def word_link_risk(path: Path) -> bool:
    """Return whether Word must skip the copy because link safety is uncertain."""
    if path.suffix.lower() not in WORD_SUFFIXES:
        return True
    try:
        with path.open("rb") as stream:
            if not _bounded_directory(stream):
                return True
            with ZipFile(stream) as package:
                return _scan_package(package)
    except (
        OSError,
        BadZipFile,
        ValueError,
        LookupError,
        NotImplementedError,
        expat.ExpatError,
        zlib.error,
    ):
        # Unknown package structure is a reason to try another converter.
        return True
