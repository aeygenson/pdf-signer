"""Hostile marker contents and links around publication and backup slots."""

import os
from pathlib import Path

import pytest

from pdf_signer.library import migrate


def _backup(tmp_path: Path) -> Path:
    backup = tmp_path / "legacy-library"
    backup.mkdir()
    return backup


@pytest.mark.parametrize(
    "content", [str(os.getpid()), "not-a-pid", "9" * 40, "-5", "1e3"]
)
def test_fresh_foreign_backup_marker_never_loses_legacy_file(
    tmp_path: Path, content: str
) -> None:
    source = tmp_path / "library.json"
    source.write_bytes(b"original")
    backup = _backup(tmp_path)
    marker = backup / ".library.json.pending"
    marker.write_text(content, encoding="ascii")
    assert migrate.finish_backup(tmp_path)
    assert not source.exists()
    kept = [p for p in backup.iterdir() if not p.name.endswith(".pending")]
    assert [p.read_bytes() for p in kept] == [b"original"]


def test_live_owner_marker_is_kept(tmp_path: Path) -> None:
    source = tmp_path / "library.json"
    source.write_bytes(b"original")
    backup = _backup(tmp_path)
    marker = backup / ".library.json.pending"
    marker.write_text(str(os.getpid()), encoding="ascii")
    assert migrate.finish_backup(tmp_path)
    assert marker.read_text(encoding="ascii") == str(os.getpid())
    assert (backup / "library.json.1").read_bytes() == b"original"


def test_existing_backup_is_never_overwritten(tmp_path: Path) -> None:
    source = tmp_path / "library.json"
    source.write_bytes(b"new")
    backup = _backup(tmp_path)
    (backup / "library.json").write_bytes(b"older")
    assert migrate.finish_backup(tmp_path)
    assert (backup / "library.json").read_bytes() == b"older"
    assert (backup / "library.json.1").read_bytes() == b"new"


def test_dangling_symlink_target_is_not_replaced(tmp_path: Path) -> None:
    root = tmp_path / "library"
    root.mkdir(mode=0o700)
    victim = tmp_path / "victim"
    (root / "library.sqlite3").symlink_to(victim)
    stage = root / ".stage"
    stage.write_bytes(b"x")
    assert migrate._publish(stage, root) is False
    assert not victim.exists()
    assert (root / "library.sqlite3").is_symlink()


def test_publish_is_idempotent_when_target_exists(tmp_path: Path) -> None:
    root = tmp_path / "library"
    root.mkdir(mode=0o700)
    (root / "library.sqlite3").write_bytes(b"committed")
    stage = root / ".stage"
    stage.write_bytes(b"other")
    assert migrate._publish(stage, root) is False
    assert (root / "library.sqlite3").read_bytes() == b"committed"
