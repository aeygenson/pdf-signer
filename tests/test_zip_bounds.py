from io import BytesIO
from pathlib import Path
from struct import pack, pack_into
from zipfile import ZipFile

import pytest

from pdf_signer.core.zip_bounds import bounded_directory


def test_complete_classic_directory_is_accepted() -> None:
    with BytesIO() as stream:
        with ZipFile(stream, "w") as archive:
            archive.writestr("part", b"data")
            archive.comment = b"comment"
        assert bounded_directory(
            stream, size_limit=512, entry_limit=1, directory_limit=64
        )


@pytest.mark.parametrize(
    ("count", "directory", "offset", "comment", "entry_limit", "directory_limit"),
    [
        pytest.param(2, b"", 0, 0, 1, 64, id="entry-limit"),
        pytest.param(0, b"x" * 65, 0, 0, 1, 64, id="directory-limit"),
        pytest.param(0, b"PK\x06\x07" + bytes(16), 20, 0, 1, 64, id="zip64-locator"),
        pytest.param(0, b"", 9, 0, 1, 64, id="wrong-offset"),
        pytest.param(1, b"PK\x01\x02", 0, 0, 1, 64, id="truncated-header"),
        pytest.param(0, b"", 0, 1, 1, 64, id="comment-length"),
    ],
)
def test_malformed_or_excessive_directory_is_rejected(
    count: int,
    directory: bytes,
    offset: int,
    comment: int,
    entry_limit: int,
    directory_limit: int,
) -> None:
    end = bytearray(
        pack(
            "<4s4H2IH",
            b"PK\x05\x06",
            0,
            0,
            count,
            count,
            len(directory) - offset if offset <= len(directory) else 0,
            offset,
            comment,
        )
    )
    with BytesIO(directory + end) as stream:
        assert not bounded_directory(
            stream,
            size_limit=512,
            entry_limit=entry_limit,
            directory_limit=directory_limit,
        )


def test_file_above_size_limit_is_rejected(tmp_path: Path) -> None:
    with (tmp_path / "large.zip").open("w+b") as stream:
        stream.truncate(1025)
        assert not bounded_directory(
            stream, size_limit=1024, entry_limit=1, directory_limit=64
        )


def test_multidisk_archive_is_rejected() -> None:
    with BytesIO() as stream:
        with ZipFile(stream, "w"):
            pass
        data = bytearray(stream.getvalue())
    pack_into("<H", data, 4, 1)
    with BytesIO(data) as stream:
        assert not bounded_directory(
            stream, size_limit=512, entry_limit=1, directory_limit=64
        )


def _two_entry_zip() -> BytesIO:
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("a", b"1")
        archive.writestr("b", b"2")
    return stream


def test_valid_archive_is_refused_only_by_entry_limit() -> None:
    with _two_entry_zip() as stream:
        assert bounded_directory(
            stream, size_limit=4096, entry_limit=2, directory_limit=4096
        )
        assert not bounded_directory(
            stream, size_limit=4096, entry_limit=1, directory_limit=4096
        )


def test_valid_archive_is_refused_only_by_directory_limit() -> None:
    with _two_entry_zip() as stream:
        length = 2 * 46 + 2  # two central headers plus one-byte names
        assert bounded_directory(
            stream, size_limit=4096, entry_limit=8, directory_limit=length
        )
        assert not bounded_directory(
            stream, size_limit=4096, entry_limit=8, directory_limit=length - 1
        )


def test_size_limit_is_inclusive() -> None:
    with _two_entry_zip() as stream:
        size = len(stream.getvalue())
        assert bounded_directory(
            stream, size_limit=size, entry_limit=8, directory_limit=4096
        )
        assert not bounded_directory(
            stream, size_limit=size - 1, entry_limit=8, directory_limit=4096
        )
