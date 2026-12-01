"""Open the SQLite library or expose legacy data in read-only mode."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from pdf_signer.core.fsutil import ensure_private_dir, validate_private_file
from pdf_signer.paths import (
    legacy_backup_dir,
    library_db,
    library_dir,
    library_sidecars,
    library_staging_prefix,
)

from .db import DbProblem, LibraryDb, StaleError
from .legacy import image_size, legacy_paths, legacy_png, read_legacy
from .migrate import (
    MigrationError,
    clean_staging,
    create_empty,
    finish_backup,
    has_legacy,
    migrate,
)
from .model import LibraryError, LibraryItem, Person, defaults

log = logging.getLogger("pdf_signer.library.store")


def _same_file(path: Path, entry: Path) -> bool:
    try:
        return path.samefile(entry)
    except FileNotFoundError:
        # A new export or an absent SQLite sidecar has no identity yet.
        return False


class LibraryStorage(QObject):
    """Track the current library snapshot and its storage availability."""

    changed = Signal()

    def __init__(self, root: Path | None = None) -> None:
        """Load the library rooted at the specified directory."""
        super().__init__()
        self._root = (library_dir() if root is None else root).absolute()
        self._db = LibraryDb(library_db(self._root))
        self._people = defaults()
        self._items: list[LibraryItem] = []
        self._revision = 0
        self._legacy = False
        self.read_only = False
        self.open_error: str | None = None
        self.notice: str | None = None
        self.notice_args: dict[str, int] = {}
        self._load()

    def reload(self) -> None:
        """Refresh metadata and retry opening a temporarily unavailable database."""
        before = self._state()
        self._load()
        if before != self._state():
            self.changed.emit()

    def _state(self) -> tuple[int, str | None, bool, str | None]:
        return self._revision, self.open_error, self.read_only, self.notice

    def _load(self) -> None:
        self.open_error = None
        self.read_only = False
        try:
            self._open()
        except DbProblem as error:
            self._open_failed(f"library.open_{error.kind}")
        except PermissionError:
            self._open_failed("library.open_permissions")
        except OSError:
            self._open_failed("library.open_io")

    def _open(self) -> None:
        ensure_private_dir(self._root)
        clean_staging(self._root)
        backup_failed = False
        if not self._db.path.exists() and not self._db.path.is_symlink():
            if self._legacy:
                self.read_only = True
                return
            if has_legacy(self._root):
                try:
                    report = migrate(self._root)
                except MigrationError as error:
                    self._people, self._items, _ = read_legacy(self._root)
                    self.read_only = self._legacy = True
                    self._revision = 0
                    self.notice = "library.migration_failed"
                    self.notice_args = {}
                    log.warning(
                        "Could not migrate library (%s)", type(error.__cause__).__name__
                    )
                    return
                self.notice = (
                    "library.migrated_partial" if report.skipped else "library.migrated"
                )
                self.notice_args = {"n": report.skipped}
                backup_failed = report.backup_failed
            else:
                try:
                    create_empty(self._root)
                except TimeoutError:
                    self._open_failed("library.unavailable")
                    return
        self._legacy = False
        if self.notice == "library.migration_failed":
            self.notice = None
        self._check_location()
        self._db.check()
        snapshot = self._db.load()
        self._people, self._items = snapshot.people, snapshot.items
        self._revision = snapshot.revision
        if snapshot.dropped:
            self.notice = "library.rows_skipped"
            self.notice_args = {"n": snapshot.dropped}
        if backup_failed or not finish_backup(self._root):
            self.notice = "library.backup_failed"
            self.notice_args = {}
        elif self.notice == "library.backup_failed":
            self.notice = None

    def _check_location(self) -> None:
        ensure_private_dir(self._root, create=False)
        try:
            validate_private_file(self._db.path)
        except PermissionError:
            # Publication can briefly leave the staged hard link in place.
            clean_staging(self._root)
            validate_private_file(self._db.path)
        journal, wal, shm = library_sidecars(self._root)
        validate_private_file(journal)
        if any(path.exists() or path.is_symlink() for path in (wal, shm)):
            raise DbProblem("corrupt")

    def _check_export_target(self, path: Path) -> None:
        target = path.resolve()
        protected = (
            self._db.path,
            *library_sidecars(self._root),
            *legacy_paths(self._root),
            legacy_backup_dir(self._root),
        )
        ancestors = (target, *target.parents)
        for entry in protected:
            if target.is_relative_to(entry) or any(
                _same_file(ancestor, entry) for ancestor in ancestors
            ):
                raise LibraryError("library.save_failed")
        if target.parent == self._root and target.name.startswith(
            library_staging_prefix(self._root)
        ):
            raise LibraryError("library.save_failed")

    def _open_failed(self, key: str) -> None:
        self.read_only = True
        self.open_error = key
        self._people, self._items = defaults(), []
        self._revision = 0
        log.warning("Could not open library (%s)", key)

    def _prepare(self) -> None:
        self.reload()
        if self.open_error == "library.open_locked":
            raise LibraryError("library.busy")
        if self.open_error:
            raise LibraryError("library.save_failed")
        if self.read_only:
            raise LibraryError("library.read_only")

    def _commit(
        self,
        people: list[Person],
        items: list[LibraryItem],
        new_png: dict[str, bytes] | None = None,
    ) -> None:
        if (people, items) == (self._people, self._items):
            return
        with self._changing():
            revision = self._db.commit(people, items, new_png or {}, self._revision)
        self._accept(people, items, revision)

    @contextmanager
    def _changing(self) -> Iterator[None]:
        try:
            self._check_location()
            yield
        except StaleError as error:
            self.reload()
            raise LibraryError("library.changed") from error
        except DbProblem as error:
            raise LibraryError(
                "library.busy" if error.kind == "locked" else "library.save_failed"
            ) from error
        except OSError as error:
            raise LibraryError("library.save_failed") from error

    def _accept(
        self, people: list[Person], items: list[LibraryItem], revision: int
    ) -> None:
        self._revision = revision
        self._people, self._items = people, items
        self.changed.emit()

    def _read_image(self, item: LibraryItem) -> bytes:
        png: bytes | None
        try:
            if self._legacy:
                png = legacy_png(self._root, item.id)
            else:
                self._check_location()
                png = self._db.png(item.id)
            if png is not None and image_size(png) == (item.width, item.height):
                return png
        except (OSError, LibraryError, DbProblem) as error:
            raise LibraryError("library.missing_image") from error
        raise LibraryError("library.missing_image")
