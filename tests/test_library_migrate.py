import os
import time
from pathlib import Path

import pytest
from test_library_store import _legacy_fixture

from pdf_signer.library import migrate
from pdf_signer.library.db import LibraryDb
from pdf_signer.library.imaging import make_png
from pdf_signer.library.legacy import read_legacy
from pdf_signer.library.model import LibraryError
from pdf_signer.library.store import Library


@pytest.fixture
def png() -> bytes:
    return make_png(bytes([255, 0]) * 300, 600, 1, (0, 0, 0))


def test_migration_round_trip_and_rerun(tmp_path: Path, png: bytes) -> None:
    items = _legacy_fixture(tmp_path, png, 3)
    index = tmp_path / "library.json"
    original = index.read_bytes()
    (tmp_path / "library.json.bad").write_bytes(b"old backup")
    library = Library(tmp_path)
    assert library.open_error is None
    assert library.notice == "library.migrated"
    assert library.items() == items
    assert all(library.png_bytes(item.id) == png for item in items)
    backup = tmp_path / "legacy-library"
    assert (backup / "library.json").read_bytes() == original
    assert (backup / "library.json.bad").read_bytes() == b"old backup"
    assert not index.exists()
    names = sorted(path.relative_to(backup) for path in backup.rglob("*"))
    assert Library(tmp_path).items() == items
    assert sorted(path.relative_to(backup) for path in backup.rglob("*")) == names


def test_missing_index_adopts_orphans(tmp_path: Path, png: bytes) -> None:
    item = _legacy_fixture(tmp_path, png, 1)[0]
    (tmp_path / "library.json").unlink()
    library = Library(tmp_path)
    assert library.png_bytes(item.id) == png
    assert library.get(item.id).label != item.label


@pytest.mark.parametrize("stage", ["_flush", "_compare", "_publish"])
def test_interrupted_staging_can_retry(
    tmp_path: Path, png: bytes, monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    items = _legacy_fixture(tmp_path, png, 1)
    original = getattr(migrate, stage)

    def stop_after(*args: object) -> None:
        original(*args)
        raise InterruptedError

    with monkeypatch.context() as patch:
        patch.setattr(migrate, stage, stop_after)
        first = Library(tmp_path)
        if stage != "_publish":
            assert first.read_only
            assert first.notice == "library.migration_failed"
            assert first.png_bytes(items[0].id) == png
            with pytest.raises(LibraryError, match="read_only"):
                first.rename_item(items[0].id, "Blocked")
            assert (tmp_path / "library.json").is_file()
    assert Library(tmp_path).items() == items
    assert (tmp_path / "legacy-library/library.json").is_file()


def test_hard_link_left_at_publish_is_recovered(tmp_path: Path, png: bytes) -> None:
    items = _legacy_fixture(tmp_path, png, 1)
    people, _, _ = read_legacy(tmp_path)
    target = tmp_path / "library.sqlite3"
    stage = tmp_path / "library.sqlite3.migrating-crashed"
    stage.touch()
    LibraryDb.create_new(stage, people, items, {items[0].id: png}, migrated=True)
    try:
        target.hardlink_to(stage)
    except OSError:
        pytest.skip("Requires hard-link support")
    assert Library(tmp_path).items() == items
    assert not stage.exists()
    assert (tmp_path / "legacy-library/library.json").is_file()


@pytest.mark.parametrize("after", ["library.json", "library.json.bad", "signatures"])
def test_restart_finishes_backup_after_each_move(
    tmp_path: Path, png: bytes, monkeypatch: pytest.MonkeyPatch, after: str
) -> None:
    items = _legacy_fixture(tmp_path, png, 1)
    (tmp_path / "library.json.bad").write_bytes(b"bad")

    class StopForCrash(BaseException):
        pass

    move = migrate._move_to_backup

    def stop(source: Path, backup: Path) -> None:
        move(source, backup)
        if source.name == after:
            raise StopForCrash

    with monkeypatch.context() as patch:
        patch.setattr(migrate, "_move_to_backup", stop)
        with pytest.raises(StopForCrash):
            Library(tmp_path)
    assert Library(tmp_path).items() == items
    backup = tmp_path / "legacy-library"
    assert (backup / "library.json").exists()
    assert (backup / "library.json.bad").read_bytes() == b"bad"
    assert (backup / "signatures" / f"{items[0].id}.png").read_bytes() == png


def test_collision_and_stale_temporary(tmp_path: Path, png: bytes) -> None:
    _legacy_fixture(tmp_path, png, 1)
    stage = tmp_path / "library.sqlite3.migrating-old"
    stage.touch()
    old = time.time() - 7200
    os.utime(stage, (old, old))
    backup = tmp_path / "legacy-library"
    backup.mkdir()
    first = backup / "library.json"
    first.write_bytes(b"earlier index")
    Library(tmp_path)
    assert not stage.exists()
    assert first.read_bytes() == b"earlier index"
    assert (backup / "library.json.1").is_file()


def test_current_process_stage_survives_cleanup(tmp_path: Path) -> None:
    active = tmp_path / f"library.sqlite3.migrating-{os.getpid()}-active"
    abandoned = tmp_path / "library.sqlite3.migrating-0-dead"
    active.touch()
    abandoned.touch()
    migrate.clean_staging(tmp_path)
    assert active.exists()
    assert not abandoned.exists()


def test_backup_failure_leaves_database_usable_and_retries(
    tmp_path: Path, png: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    items = _legacy_fixture(tmp_path, png, 1)
    move = migrate._move_to_backup

    def fail_on_images(source: Path, backup: Path) -> None:
        if source.name == "signatures":
            raise PermissionError
        move(source, backup)

    with monkeypatch.context() as patch:
        patch.setattr(migrate, "_move_to_backup", fail_on_images)
        library = Library(tmp_path)
        assert library.notice == "library.backup_failed"
        assert not library.read_only
        assert library.png_bytes(items[0].id) == png
        assert (tmp_path / "signatures").is_dir()
    library.reload()
    assert library.notice is None
    assert (tmp_path / "legacy-library" / "signatures").is_dir()


def test_compare_failure_keeps_original_bytes(
    tmp_path: Path, png: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    items = _legacy_fixture(tmp_path, png, 1)
    with monkeypatch.context() as patch:
        patch.setattr(LibraryDb, "png", lambda *_: b"wrong copy")
        library = Library(tmp_path)
        assert library.notice == "library.migration_failed"
        assert library.png_bytes(items[0].id) == png
    assert not (tmp_path / "library.sqlite3").exists()
    assert Library(tmp_path).items() == items
