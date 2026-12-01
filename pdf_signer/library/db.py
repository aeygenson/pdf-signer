"""Read and update the SQLite signature library."""

import sqlite3
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import closing, contextmanager
from dataclasses import astuple, dataclass, replace
from pathlib import Path
from typing import Literal

from .model import LibraryItem, Person, parse_item, parse_person
from .schema import APPLICATION_ID, SCHEMA, SCHEMA_STATEMENTS

type ImageReader = Callable[[str], bytes | None]
type NewImages = Mapping[str, bytes] | Callable[[str], bytes]
type Change[Result] = tuple[
    Sequence[Person], Sequence[LibraryItem], Mapping[str, bytes], Result
]


class DbProblem(Exception):  # noqa: N818  # PY-NAME-3: The approved library design names this exception DbProblem.
    """Identify an unusable database."""

    def __init__(self, kind: Literal["corrupt", "locked", "version", "io"]) -> None:
        """Record the database failure category."""
        self.kind = kind
        super().__init__(kind)


class StaleError(Exception):
    """Report a concurrent change since metadata was loaded."""


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Hold validated metadata from one database revision."""

    people: list[Person]
    items: list[LibraryItem]
    revision: int
    dropped: int


def _revision(connection: sqlite3.Connection) -> int:
    row = connection.execute("SELECT value FROM meta WHERE key = 'revision'").fetchone()
    value: object = row[0] if row else None
    if not isinstance(value, str) or not value.isascii() or not value.isdecimal():
        raise DbProblem("corrupt")
    try:
        revision = int(value)
    except ValueError as error:
        raise DbProblem("corrupt") from error
    if revision < 1:
        raise DbProblem("corrupt")
    return revision


def _load(connection: sqlite3.Connection) -> Snapshot:
    people = []
    items = []
    dropped = 0
    for row in connection.execute("SELECT id, name, role FROM person ORDER BY pos"):
        if person := parse_person(dict(row)):
            people.append(person)
        else:
            dropped += 1
    if not people and not dropped:
        raise DbProblem("corrupt")
    ids = {person.id for person in people}
    keys = set()
    for row in connection.execute(
        "SELECT id, person, kind, label, width, height, source, hotkey, created "
        "FROM item ORDER BY pos"
    ):
        item = parse_item(dict(row))
        if item is None or item.person not in ids:
            dropped += 1
            continue
        if item.hotkey in keys:
            item = replace(item, hotkey=None)
        keys.add(item.hotkey)
        items.append(item)
    return Snapshot(people, items, _revision(connection), dropped)


def _write_people(
    connection: sqlite3.Connection, people: Sequence[Person], old: Snapshot
) -> None:
    old_rows = {person.id: (person, pos) for pos, person in enumerate(old.people)}
    for pos, person in enumerate(people):
        values = (*astuple(person), pos)
        if person.id not in old_rows:
            connection.execute("INSERT INTO person VALUES (?, ?, ?, ?)", values)
        elif old_rows[person.id] != (person, pos):
            connection.execute(
                "UPDATE person SET name=?, role=?, pos=? WHERE id=?",
                (person.name, person.role, pos, person.id),
            )


def _write_items(
    connection: sqlite3.Connection,
    items: Sequence[LibraryItem],
    png_by_id: NewImages,
    old: Snapshot,
) -> None:
    old_rows = {item.id: (item, pos) for pos, item in enumerate(old.items)}
    for pos, item in enumerate(items):
        if item.id not in old_rows:
            connection.execute(
                "INSERT INTO item VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    *astuple(item),
                    pos,
                    png_by_id(item.id) if callable(png_by_id) else png_by_id[item.id],
                ),
            )
        elif old_rows[item.id] != (item, pos):
            connection.execute(
                """UPDATE item SET person=?, kind=?, label=?, width=?, height=?,
                   source=?, hotkey=?, created=?, pos=? WHERE id=?""",
                (*astuple(item)[1:], pos, item.id),
            )


def _delete_removed(
    connection: sqlite3.Connection,
    people: Sequence[Person],
    items: Sequence[LibraryItem],
    old: Snapshot,
) -> None:
    item_ids = {item.id for item in items}
    connection.executemany(
        "DELETE FROM item WHERE id=?",
        ((entry.id,) for entry in old.items if entry.id not in item_ids),
    )
    person_ids = {person.id for person in people}
    for person in old.people:
        if person.id in person_ids:
            continue
        # An unreadable item must survive, even when its owner is selected for deletion.
        if connection.execute(
            "SELECT 1 FROM item WHERE person=?", (person.id,)
        ).fetchone():
            raise DbProblem("io")
        connection.execute("DELETE FROM person WHERE id=?", (person.id,))


def _read_png(connection: sqlite3.Connection, item_id: str) -> bytes | None:
    row = connection.execute("SELECT png FROM item WHERE id=?", (item_id,)).fetchone()
    return row[0] if row and isinstance(row[0], bytes) else None


class LibraryDb:
    """Use a short-lived connection for each database operation."""

    def __init__(self, path: Path, *, read_only: bool = False) -> None:
        """Remember the database location."""
        self.path = path
        self._read_only = read_only

    @contextmanager
    def _connect(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        mode = "ro" if self._read_only else "rw"
        try:
            with closing(
                sqlite3.connect(
                    f"{self.path.as_uri()}?mode={mode}", uri=True, isolation_level=None
                )
            ) as connection:
                connection.row_factory = sqlite3.Row
                connection.execute("PRAGMA busy_timeout=5000")
                connection.execute("PRAGMA trusted_schema=OFF")
                connection.execute("PRAGMA foreign_keys=ON")
                connection.execute("PRAGMA synchronous=FULL")
                connection.execute("PRAGMA secure_delete=ON")
                if write:
                    connection.execute("PRAGMA journal_mode=DELETE")
                yield connection
        except sqlite3.Error as error:
            code = (getattr(error, "sqlite_errorcode", 0) or 0) & 0xFF
            if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise DbProblem("locked") from error
            if code in (
                sqlite3.SQLITE_CANTOPEN,
                sqlite3.SQLITE_IOERR,
                sqlite3.SQLITE_FULL,
                sqlite3.SQLITE_READONLY,
            ):
                raise DbProblem("io") from error
            raise DbProblem("corrupt") from error

    @classmethod
    def create_new(
        cls,
        path: Path,
        people: Sequence[Person],
        items: Sequence[LibraryItem],
        png_by_id: NewImages,
        *,
        migrated: bool,
    ) -> None:
        """Initialize the caller's exclusively created staging file."""
        with cls(path)._connect(write=True) as connection, connection:
            connection.executescript(
                f"BEGIN IMMEDIATE; PRAGMA application_id={APPLICATION_ID};"
                f"PRAGMA user_version=1;{SCHEMA}"
            )
            empty = Snapshot([], [], 0, 0)
            _write_people(connection, people, empty)
            _write_items(connection, items, png_by_id, empty)
            connection.executemany(
                "INSERT INTO meta VALUES (?, ?)",
                [("revision", "1"), ("migrated", str(int(migrated)))],
            )

    def check(self) -> None:
        """Verify database identity, version, and structural integrity."""
        with self._connect() as connection:
            app_id = connection.execute("PRAGMA application_id").fetchone()[0]
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if app_id == APPLICATION_ID and version > 1:
                raise DbProblem("version")
            if app_id != APPLICATION_ID or version != 1:
                raise DbProblem("corrupt")
            schema = "SELECT sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*'"
            if {row[0] for row in connection.execute(schema)} != SCHEMA_STATEMENTS:
                raise DbProblem("corrupt")
            if [row[0] for row in connection.execute("PRAGMA quick_check")] != ["ok"]:
                raise DbProblem("corrupt")

    def load(self) -> Snapshot:
        """Read metadata without fetching image blobs."""
        with self._connect() as connection, connection:
            connection.execute("BEGIN")
            return _load(connection)

    def commit(
        self,
        people: Sequence[Person],
        items: Sequence[LibraryItem],
        new_png: Mapping[str, bytes],
        expected_revision: int,
    ) -> int:
        """Apply changes atomically if the caller's revision is current."""
        snapshot, _ = self.update(
            expected_revision, lambda _old, _read: (people, items, new_png, None)
        )
        return snapshot.revision

    def update[Result](
        self,
        expected_revision: int,
        prepare: Callable[[Snapshot, ImageReader], Change[Result]],
    ) -> tuple[Snapshot, Result]:
        """Plan and apply an update under one write lock."""
        with self._connect(write=True) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            old = _load(connection)
            if old.revision != expected_revision:
                raise StaleError
            people, items, new_png, result = prepare(
                old, lambda item_id: _read_png(connection, item_id)
            )
            if (people, items) == (old.people, old.items):
                return old, result
            _write_people(connection, people, old)
            _write_items(connection, items, new_png, old)
            _delete_removed(connection, people, items, old)
            revision = old.revision + 1
            connection.execute(
                "UPDATE meta SET value=? WHERE key='revision'", (str(revision),)
            )
        return Snapshot(list(people), list(items), revision, old.dropped), result

    def png(self, item_id: str) -> bytes | None:
        """Read one stored image without reading other blobs."""
        with self._connect() as connection:
            return _read_png(connection, item_id)

    def export_snapshot(
        self, *, max_bytes: int | None = None, max_items: int | None = None
    ) -> tuple[list[Person], list[LibraryItem], dict[str, bytes]]:
        """Read all usable records and images from one revision."""
        with self._connect() as connection, connection:
            connection.execute("BEGIN")
            snapshot = _load(connection)
            if snapshot.dropped:
                raise DbProblem("corrupt")
            if max_items is not None and len(snapshot.items) > max_items:
                raise OverflowError
            pngs = {}
            total = 0
            for item in snapshot.items:
                if (png := _read_png(connection, item.id)) is not None:
                    total += len(png)
                    if max_bytes is not None and total > max_bytes:
                        raise OverflowError
                    pngs[item.id] = png
            return snapshot.people, snapshot.items, pngs
