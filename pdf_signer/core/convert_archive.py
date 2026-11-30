"""Identify supported Writer documents inside ZIP containers."""

import zlib
from pathlib import Path
from typing import Final
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

from pdf_signer.core.zip_bounds import bounded_directory

_CONTENT_TYPES: Final = "[Content_Types].xml"
_CONTENT_NS: Final = "{http://schemas.openxmlformats.org/package/2006/content-types}"
_MAX_MANIFEST: Final = 1024 * 1024
_PACKAGE_LIMIT: Final = 64 * 1024 * 1024
_ENTRY_LIMIT: Final = 2048
_DIRECTORY_LIMIT: Final = 2 * 1024 * 1024
_WORD_TYPES: Final = frozenset(
    {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.template.main+xml",
        "application/vnd.ms-word.document.macroEnabled.main+xml",
        "application/vnd.ms-word.template.macroEnabledTemplate.main+xml",
    }
)
_ODF_TYPES: Final = frozenset(
    {
        b"application/vnd.oasis.opendocument.text",
        b"application/vnd.oasis.opendocument.text-template",
    }
)


class _ManifestBuilder(ET.TreeBuilder):
    def doctype(self, _name: str, _pubid: str | None, _system: str | None) -> None:
        raise ET.ParseError("Document type declarations are unsupported")


def _read_member(archive: ZipFile, name: str, limit: int) -> bytes:
    if archive.getinfo(name).file_size > limit:
        raise BadZipFile("Office format metadata exceeds the size limit")
    with archive.open(name) as member:
        return member.read(limit + 1)


def _has_word_main_part(archive: ZipFile) -> bool:
    manifest = _read_member(archive, _CONTENT_TYPES, _MAX_MANIFEST)
    parser = ET.XMLParser(target=_ManifestBuilder())  # noqa: S314  # PY-SEC-1: The target rejects DTDs and input is bounded.
    parser.feed(manifest)
    root = parser.close()
    if root.tag != f"{_CONTENT_NS}Types":
        return False
    members = set(archive.namelist())
    return any(
        part.get("ContentType") in _WORD_TYPES
        and (name := part.get("PartName", "")).startswith("/")
        and name[1:] in members
        for part in root.iterfind(f"{_CONTENT_NS}Override")
    )


def is_writer_archive(source: Path) -> bool:
    """Accept ZIP containers declaring an OpenDocument text or Word main part."""
    try:
        with source.open("rb") as stream:
            if not bounded_directory(
                stream,
                size_limit=_PACKAGE_LIMIT,
                entry_limit=_ENTRY_LIMIT,
                directory_limit=_DIRECTORY_LIMIT,
            ):
                return False
            with ZipFile(stream) as archive:
                if any(
                    entry.flag_bits & 1
                    or entry.compress_type not in {ZIP_STORED, ZIP_DEFLATED}
                    for entry in archive.infolist()
                ):
                    return False
                if "mimetype" in archive.namelist():
                    return (
                        _read_member(archive, "mimetype", max(map(len, _ODF_TYPES)))
                        in _ODF_TYPES
                    )
                return _has_word_main_part(archive)
    except OSError, BadZipFile, ET.ParseError, LookupError, EOFError, zlib.error:
        # Non-ZIP files and archives without supported metadata cannot enter Writer.
        return False
