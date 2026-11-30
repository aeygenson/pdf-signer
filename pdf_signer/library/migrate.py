"""Publish a checked database and retain legacy files for recovery."""

import logging
import os
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Final

from pdf_signer.core.directory_lock import directory_lock
from pdf_signer.core.fsutil import ensure_private_dir, read_private_bytes
from pdf_signer.core.platform import process_exists
from pdf_signer.paths import (
    legacy_backup_dir,
    library_db,
    library_publish_lock,
    library_staging_prefix,
)

from .db import DbProblem, LibraryDb
from .legacy import image_size, legacy_paths, legacy_png, read_legacy
from .model import LibraryError, LibraryItem, Person, defaults

log = logging.getLogger("pdf_signer.library.store")
_PUBLISH_TIMEOUT: Final = 5.0
_MARKER_MAX_AGE: Final = 3600


class MigrationError(Exception):
    """Report failure before a checked database was published."""


@dataclass(frozen=True, slots=True)
class MigrationReport:
    """Count migrated and skipped records and identify the backup."""

    items: int
    skipped: int
    backup: str
    backup_failed: bool = False


def has_legacy(root: Path) -> bool:
    """Detect legacy files, including dangling links that must be rejected."""
    return any(path.exists() or path.is_symlink() for path in legacy_paths(root))


def _sync_dir(root: Path) -> None:
    if sys.platform != "win32":
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def clean_staging(root: Path) -> None:
    """Remove abandoned staging files and finish a published hard link."""
    target = library_db(root)
    prefix = library_staging_prefix(root)
    for path in root.glob(f"{prefix}*"):
        try:
            info = path.lstat()
            linked = not path.is_symlink() and target.exists() and path.samefile(target)
            owner = path.name.removeprefix(prefix).partition("-")[0]
            abandoned = (
                not process_exists(int(owner))
                if owner.isascii() and owner.isdecimal() and len(owner) <= 10
                else time.time() - info.st_mtime > 3600
            )
            if linked or abandoned:
                path.unlink()
        except FileNotFoundError:
            log.debug("Another process removed a staging entry")
    marker = library_publish_lock(root)
    if target.exists() and marker.exists():
        try:
            with directory_lock(root, time.monotonic()):
                _clear_abandoned(marker)
        except OSError:
            log.debug("Could not clean the publication marker")


@contextmanager
def _staging(root: Path) -> Iterator[Path]:
    with NamedTemporaryFile(
        dir=root, prefix=f"{library_staging_prefix(root)}{os.getpid()}-", delete=False
    ) as stream:
        path = Path(stream.name)
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)


def _clear_abandoned(marker: Path, *, expire_live: bool = False) -> None:
    try:
        owner = read_private_bytes(marker, 10)
        age = time.time() - marker.stat().st_mtime
    except FileNotFoundError:
        return
    # Under the directory lock an empty marker means initialization stopped.
    if not owner or (expire_live and age > _MARKER_MAX_AGE):
        marker.unlink()
    elif owner.isdigit() and len(owner) <= 10:
        if not process_exists(int(owner)):
            marker.unlink()
    elif age > _MARKER_MAX_AGE:
        marker.unlink()


@contextmanager
def _reservation(marker: Path) -> Iterator[None]:
    fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(str(os.getpid()).encode("ascii"))
        yield
    finally:
        marker.unlink()


def _publish(stage: Path, root: Path) -> bool:
    target = library_db(root)
    marker = library_publish_lock(root)
    deadline = time.monotonic() + _PUBLISH_TIMEOUT
    while True:
        # Serialize the fast path too in case hard linking fails for only one writer.
        with directory_lock(root, deadline):
            _clear_abandoned(marker)
            if target.exists() or target.is_symlink():
                return False
            if not marker.exists():
                return _publish_uncontended(stage, target, marker)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Library publication is busy")
        time.sleep(min(0.02, remaining))


def _publish_uncontended(stage: Path, target: Path, marker: Path) -> bool:
    try:
        os.link(stage, target)
    except FileExistsError:
        return False
    except OSError:
        with _reservation(marker):
            if target.exists() or target.is_symlink():
                return False
            stage.replace(target)
    else:
        stage.unlink(missing_ok=True)
    _sync_dir(target.parent)
    return True


def _clean_backup_markers(source: Path, backup: Path) -> None:
    for marker in backup.glob(f".{source.name}*.pending"):
        suffix = marker.name.removeprefix(f".{source.name}").removesuffix(".pending")
        if not suffix or (suffix.startswith(".") and suffix[1:].isdecimal()):
            _clear_abandoned(marker, expire_live=True)


def finish_backup(root: Path) -> bool:
    """Move legacy entries to the backup directory, preserving collisions."""
    backup = legacy_backup_dir(root)
    try:
        if not has_legacy(root) and (
            not backup.is_dir() or not any(backup.glob(".*.pending"))
        ):
            return True
        ensure_private_dir(backup)
        with directory_lock(backup, time.monotonic() + _PUBLISH_TIMEOUT):
            for source in legacy_paths(root):
                _clean_backup_markers(source, backup)
                _move_to_backup(source, backup)
            _sync_dir(backup)
            _sync_dir(root)
    except OSError as error:
        log.warning("Could not finish library backup (%s)", type(error).__name__)
        return False
    return True


def _move_to_backup(source: Path, backup: Path) -> None:
    # A sibling reservation lets Windows rename directories to an absent target.
    if not source.exists() and not source.is_symlink():
        return
    slot = 0
    while True:
        target = backup / (source.name if slot == 0 else f"{source.name}.{slot}")
        reservation = target.with_name(f".{target.name}.pending")
        if not (target.exists() or target.is_symlink() or reservation.exists()):
            with _reservation(reservation):
                source.replace(target)
            return
        slot += 1


def create_empty(root: Path) -> None:
    """Publish an empty library without replacing a concurrent winner."""
    ensure_private_dir(root)
    with _staging(root) as stage:
        LibraryDb.create_new(stage, defaults(), [], {}, migrated=False)
        _flush(stage)
        _publish(stage, root)


def _flush(stage: Path) -> None:
    with stage.open("r+b") as stream:
        os.fsync(stream.fileno())


def _checked_image(root: Path, item: LibraryItem) -> bytes:
    png = legacy_png(root, item.id)
    if image_size(png) != (item.width, item.height):
        raise LibraryError("library.bad_image")
    return png


def _valid_items(root: Path, items: list[LibraryItem]) -> dict[str, LibraryItem]:
    valid = {}
    for item in items:
        try:
            _checked_image(root, item)
        except LibraryError, FileNotFoundError:
            continue
        valid[item.id] = item
    return valid


def _compare(
    stage: Path, root: Path, people: list[Person], items: list[LibraryItem]
) -> None:
    db = LibraryDb(stage, read_only=True)
    db.check()
    snapshot = db.load()
    if snapshot.people != people or snapshot.items != items or snapshot.dropped:
        raise MigrationError
    for item in items:
        if db.png(item.id) != legacy_png(root, item.id):
            raise MigrationError


def migrate(root: Path) -> MigrationReport:
    """Migrate legacy records and verify the copy before publishing it."""
    target = library_db(root)
    try:
        clean_staging(root)
        people, items, dropped = read_legacy(root)
        by_id = _valid_items(root, items)
        valid = list(by_id.values())
        with _staging(root) as stage:
            LibraryDb.create_new(
                stage,
                people,
                valid,
                lambda item_id: _checked_image(root, by_id[item_id]),
                migrated=True,
            )
            _flush(stage)
            _compare(stage, root, people, valid)
            published = _publish(stage, root)
    except (DbProblem, LibraryError, MigrationError, OSError) as error:
        if not target.exists():
            raise MigrationError from error
        published = False
    if not published:
        return MigrationReport(0, 0, legacy_backup_dir(root).name)
    return MigrationReport(
        len(valid),
        dropped + len(items) - len(valid),
        legacy_backup_dir(root).name,
        not finish_backup(root),
    )
