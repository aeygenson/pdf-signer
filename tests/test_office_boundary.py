from pathlib import Path
from zipfile import ZipFile

import pytest
from test_office_scripts import _write_word_zip

from pdf_signer.core import convert
from pdf_signer.core.convert import ConvertError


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
