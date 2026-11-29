"""Tests for the saved-file identity record used before sharing."""

from pathlib import Path

from platform_marks import posix_only

from pdf_signer.core.share.saved_file import SavedFile


@posix_only("Creating symbolic links can require Windows privileges")
def test_read_records_resolved_regular_file(tmp_path: Path) -> None:
    target = tmp_path / "документ \u0441 'q'.pdf"
    target.write_bytes(b"%PDF-1.7\n")
    link = tmp_path / "link.pdf"
    link.symlink_to(target)
    record = SavedFile.read(link)
    assert record is not None
    assert record.path == target.resolve()
    assert record.size == 9


def test_read_rejects_missing_and_directory(tmp_path: Path) -> None:
    assert SavedFile.read(tmp_path / "missing.pdf") is None
    assert SavedFile.read(tmp_path) is None


def test_replacement_changes_identity(tmp_path: Path) -> None:
    target = tmp_path / "a.pdf"
    target.write_bytes(b"one")
    before = SavedFile.read(target)
    other = tmp_path / "b.pdf"
    other.write_bytes(b"two!")
    other.replace(target)
    after = SavedFile.read(target)
    assert before is not None
    assert after is not None
    assert before != after
