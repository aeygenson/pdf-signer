"""Exercise fallback publication and recovery of abandoned reservations."""

import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import pytest
from test_library_store import _legacy_fixture

from pdf_signer.library import migrate
from pdf_signer.library.imaging import make_png
from pdf_signer.library.store import Library

_CRASH_AFTER_RESERVATION = """
import os
import sys
from pathlib import Path

from pdf_signer.library import migrate

replace = Path.replace

def stop(source, target):
    if source.name == "library.json":
        assert target.with_name(f".{target.name}.pending").read_text() == str(os.getpid())
        os._exit(23)
    return replace(source, target)

Path.replace = stop
migrate.finish_backup(Path(sys.argv[1]))
"""


def _unsupported(_source: Path, _target: Path) -> None:
    raise OSError("hard links unavailable")


@pytest.mark.parametrize("legacy", [False, True])
def test_paused_fallback_cannot_replace_committed_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, legacy: bool
) -> None:
    root = tmp_path / "library"
    if legacy:
        png = make_png(bytes([255, 0]) * 300, 600, 1, (0, 0, 0))
        _legacy_fixture(root, png, 1)
    monkeypatch.setattr(os, "link", _unsupported)
    target = root / "library.sqlite3"
    paused, resume, second_attempted = Event(), Event(), Event()
    replace = Path.replace
    first_stage: Path | None = None
    flush = migrate._flush

    def pause_first(path: Path, destination: Path) -> Path:
        nonlocal first_stage
        if destination == target and first_stage is None:
            first_stage = path
            paused.set()
            assert resume.wait(10)
        return replace(path, destination)

    def observe_staging(stage: Path) -> None:
        flush(stage)
        if stage != first_stage and paused.is_set():
            second_attempted.set()

    def commit() -> None:
        Library(root).add_person("Committed person")

    monkeypatch.setattr(Path, "replace", pause_first)
    monkeypatch.setattr(migrate, "_flush", observe_staging)
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(Library, root)
        try:
            assert paused.wait(10)
            second = pool.submit(commit)
            assert second_attempted.wait(10)
            # The contender cannot commit while the first replace is paused.
            with pytest.raises(TimeoutError):
                second.result(timeout=0.25)
        finally:
            resume.set()
        assert first.result(timeout=10).open_error is None
        second.result(timeout=10)
    assert any(person.name == "Committed person" for person in Library(root).people())


def test_fallback_busy_fails_then_dead_lock_is_reclaimed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(os, "link", _unsupported)
    monkeypatch.setattr(migrate, "_PUBLISH_TIMEOUT", 0.0)
    lock = tmp_path / "library.sqlite3.publish.lock"
    lock.write_text(str(os.getpid()), encoding="ascii")
    with pytest.raises(TimeoutError, match="publication is busy"):
        migrate.create_empty(tmp_path)
    assert Library(tmp_path).open_error == "library.unavailable"
    assert not (tmp_path / "library.sqlite3").exists()
    assert lock.exists()
    lock.write_text("2147483647", encoding="ascii")
    migrate.create_empty(tmp_path)
    assert (tmp_path / "library.sqlite3").exists()
    assert not lock.exists()


def test_busy_migration_keeps_legacy_images_available(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "library"
    png = make_png(bytes([255, 0]) * 300, 600, 1, (0, 0, 0))
    items = _legacy_fixture(root, png, 1)
    lock = root / "library.sqlite3.publish.lock"
    lock.write_text(str(os.getpid()), encoding="ascii")
    monkeypatch.setattr(os, "link", _unsupported)
    monkeypatch.setattr(migrate, "_PUBLISH_TIMEOUT", 0.0)
    library = Library(root)
    assert library.notice == "library.migration_failed"
    assert library.read_only
    assert library.items() == items
    assert library.png_bytes(items[0].id) == png
    assert (root / "library.json").is_file()
    assert not (root / "library.sqlite3").exists()


@pytest.mark.parametrize("old", [False, True])
def test_backup_recovers_reservation_before_rename(
    tmp_path: Path, *, old: bool
) -> None:
    source = tmp_path / "library.json"
    source.write_bytes(b"original")
    backup = tmp_path / "legacy-library"
    backup.mkdir()
    marker = backup / ".library.json.pending"
    marker.write_text(str(os.getpid()) if old else "2147483647", encoding="ascii")
    if old:
        earlier = time.time() - 3601
        os.utime(marker, (earlier, earlier))
    assert migrate.finish_backup(tmp_path)
    assert list(backup.iterdir()) == [backup / "library.json"]
    assert (backup / "library.json").read_bytes() == b"original"


def test_reopen_after_process_stops_between_reservation_and_rename(
    tmp_path: Path,
) -> None:
    root = tmp_path / "library"
    Library(root)
    source = root / "library.json"
    source.write_bytes(b"original")
    crashed = subprocess.run(  # noqa: S603  # PY-SEC-2: Fixed Python probe with a separate path argument.
        [sys.executable, "-c", _CRASH_AFTER_RESERVATION, str(root)],
        check=False,
        timeout=15,
    )
    assert crashed.returncode == 23
    assert source.read_bytes() == b"original"
    assert Library(root).open_error is None
    backup = root / "legacy-library"
    assert list(backup.iterdir()) == [backup / "library.json"]
    assert (backup / "library.json").read_bytes() == b"original"
