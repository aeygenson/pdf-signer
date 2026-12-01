import os
import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest

from pdf_signer.library import db
from pdf_signer.library.imaging import make_png
from pdf_signer.library.model import SIGNATURE, LibraryError
from pdf_signer.library.store import Library


@pytest.fixture
def png() -> bytes:
    return make_png(bytes([255, 0]) * 300, 600, 1, (0, 0, 0))


def test_schema_pragmas_and_revision(tmp_path: Path, png: bytes) -> None:
    library = Library(tmp_path)
    database = db.LibraryDb(tmp_path / "library.sqlite3")
    start = database.load()
    item = library.add_item("p_me", SIGNATURE, png, label="A", source="scan")
    end = database.load()
    assert end.revision == start.revision + 1
    assert end.items == [item]
    with database._connect(write=True) as connection:
        for pragma, expected in (
            ("application_id", 0x50534C42),
            ("user_version", 1),
            ("journal_mode", "delete"),
            ("synchronous", 2),
            ("secure_delete", 1),
            ("foreign_keys", 1),
            ("busy_timeout", 5000),
        ):
            assert connection.execute(f"PRAGMA {pragma}").fetchone()[0] == expected
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE item SET width=599")
    assert sorted(path.name for path in tmp_path.iterdir()) == ["library.sqlite3"]


@pytest.mark.parametrize("phase", ["_write_people", "_write_items", "_delete_removed"])
def test_roll_back_after_each_write_phase(
    tmp_path: Path, png: bytes, monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    library = Library(tmp_path)
    old = library.add_item("p_me", SIGNATURE, png, label="Original", source="scan")
    path = tmp_path / "library.sqlite3"
    before = path.read_bytes()
    operation = getattr(db, phase)

    def fail_after(*args: object) -> None:
        operation(*args)
        raise sqlite3.OperationalError("Simulated I/O failure")

    monkeypatch.setattr(db, phase, fail_after)
    with pytest.raises(LibraryError, match=r"library\.save_failed"):
        library.rename_item(old.id, "Changed")
    assert path.read_bytes() == before
    assert library.items() == [old]


def test_stale_change_leaves_latest_data(tmp_path: Path) -> None:
    first = Library(tmp_path)
    database = db.LibraryDb(tmp_path / "library.sqlite3")
    snapshot = database.load()
    new_person = first.add_person("Affected")
    with pytest.raises(db.StaleError):
        database.commit(snapshot.people, [], {}, snapshot.revision)
    assert database.load().people[-1] == new_person


def test_png_dimensions_checked_when_a_blob_is_read(tmp_path: Path, png: bytes) -> None:
    library = Library(tmp_path)
    item = library.add_item("p_me", SIGNATURE, png, label="A", source="scan")
    database = db.LibraryDb(tmp_path / "library.sqlite3")
    snapshot = database.load()
    database.commit(snapshot.people, [replace(item, height=2)], {}, snapshot.revision)
    library.reload()
    with pytest.raises(LibraryError, match="missing_image"):
        library.png_bytes(item.id)


@pytest.mark.parametrize(
    "broken", ["garbage", "truncated", "other-app", "version", "schema"]
)
def test_corrupt_database_preserved(tmp_path: Path, broken: str) -> None:
    Library(tmp_path)
    path = tmp_path / "library.sqlite3"
    if broken == "garbage":
        path.write_bytes(b"garbage")
    elif broken == "truncated":
        path.write_bytes(path.read_bytes()[:120])
    else:
        with closing(sqlite3.connect(path)) as connection:
            if broken == "version":
                connection.execute("PRAGMA user_version=2")
            elif broken == "schema":
                connection.execute("ALTER TABLE meta DROP COLUMN value")
            else:
                connection.execute("PRAGMA application_id=123")
    saved = path.read_bytes()
    library = Library(tmp_path)
    assert library.open_error == (
        "library.open_version" if broken == "version" else "library.open_corrupt"
    )
    assert library.read_only
    assert not library.items()
    with pytest.raises(LibraryError, match=r"library\.save_failed"):
        library.add_person("Still blocked")
    assert path.read_bytes() == saved


@pytest.mark.parametrize(
    "value",
    [None, 1.5, 1, b"1", "invalid", "0", "1"],
    ids=["null", "real", "int", "blob", "text", "zero", "incompatible-schema"],
)
def test_malformed_revision_is_corrupt(tmp_path: Path, value: object) -> None:
    Library(tmp_path)
    path = tmp_path / "library.sqlite3"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("DROP TABLE meta")
        connection.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value)")
        connection.execute("INSERT INTO meta VALUES ('revision', ?)", (value,))
        assert connection.execute("PRAGMA quick_check").fetchone() == ("ok",)
    before = path.read_bytes()
    library = Library(tmp_path)
    assert library.open_error == "library.open_corrupt"
    assert library.read_only
    assert path.read_bytes() == before


@pytest.mark.parametrize("value", [1.5, b"1", "0"], ids=["real", "blob", "zero"])
def test_invalid_revision_in_current_schema(tmp_path: Path, value: object) -> None:
    Library(tmp_path)
    path = tmp_path / "library.sqlite3"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("UPDATE meta SET value=? WHERE key='revision'", (value,))
    before = path.read_bytes()
    assert Library(tmp_path).open_error == "library.open_corrupt"
    assert path.read_bytes() == before


def test_dropped_rows_are_preserved(tmp_path: Path, png: bytes) -> None:
    library = Library(tmp_path)
    item = library.add_item("p_me", SIGNATURE, png, label="A", source="scan")
    path = tmp_path / "library.sqlite3"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("UPDATE item SET id='invalid' WHERE id=?", (item.id,))
    reopened = Library(tmp_path)
    assert reopened.notice == "library.rows_skipped"
    assert reopened.notice_args == {"n": 1}
    assert not reopened.items()
    with pytest.raises(LibraryError, match="save_failed"):
        reopened.delete_person("p_me")
    reopened.add_person("Safe edit")
    assert db.LibraryDb(path).png("invalid") == png


def test_lock_timeout_and_recovery(tmp_path: Path) -> None:
    library = Library(tmp_path)
    path = tmp_path / "library.sqlite3"
    with closing(sqlite3.connect(path, isolation_level=None)) as connection:
        connection.execute("BEGIN IMMEDIATE")
        # A reserved writer allows readers to open, while other writers time out.
        reader = Library(tmp_path)
        assert reader.open_error is None
        with pytest.raises(LibraryError, match=r"library\.busy"):
            reader.add_person("Timed out")
        connection.execute("ROLLBACK")
        connection.execute("BEGIN EXCLUSIVE")
        locked = Library(tmp_path)
        assert locked.open_error == "library.open_locked"
        connection.execute("ROLLBACK")
    locked.reload()
    assert locked.open_error is None
    assert library.people() == locked.people()


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
def test_database_files_are_private(tmp_path: Path) -> None:
    root = tmp_path / "new"
    Library(root)
    assert root.stat().st_mode & 0o777 == 0o700
    assert (root / "library.sqlite3").stat().st_mode & 0o777 == 0o600
