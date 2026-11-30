"""Bound ZIP parsing before allocating central-directory entries."""

from struct import Struct
from typing import BinaryIO, Final

ZIP_PACKAGE_LIMIT: Final = 64 * 1024 * 1024

_ZIP_END: Final = Struct("<4s4H2IH")
_ZIP_END_MAGIC: Final = b"PK\x05\x06"
_CENTRAL_HEADER_SIZE: Final = 46
_MEMBER_LENGTHS: Final = Struct("<3H")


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


def bounded_directory(
    stream: BinaryIO, *, size_limit: int, entry_limit: int, directory_limit: int
) -> bool:
    """Check archive size and classic directory bounds before opening the ZIP."""
    size = stream.seek(0, 2)
    if not _ZIP_END.size <= size <= size_limit:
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
        or count > entry_limit
        or length > directory_limit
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
