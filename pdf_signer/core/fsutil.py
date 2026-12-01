"""Validate private storage and write files atomically."""

import logging
import os
import stat
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import IO, BinaryIO

from . import windows_export
from .windows_export import create_export_stage

log = logging.getLogger(__name__)


def _private_primary_group(uid: int, gid: int) -> bool:
    if sys.platform == "win32":
        return False
    import grp  # noqa: PLC0415  # PY-IMP-5: POSIX-only module used on the POSIX branch.
    import pwd  # noqa: PLC0415  # PY-IMP-5: POSIX-only module used on the POSIX branch.

    try:
        account = pwd.getpwuid(uid)
        if gid != account.pw_gid:
            return False
        group = grp.getgrgid(gid)
        return (
            group.gr_name == account.pw_name
            and all(member == account.pw_name for member in group.gr_mem)
            and all(
                entry.pw_gid != gid or entry.pw_uid == uid for entry in pwd.getpwall()
            )
        )
    except KeyError, OSError:
        return False


def _trusted_owners(root: Path) -> tuple[set[int], set[int]]:
    if sys.platform == "win32":
        return set(), set()
    # A user namespace may report a nonzero owner for the filesystem root.
    system_owners = {0, root.lstat().st_uid}
    return system_owners, system_owners | {os.geteuid()}


def ensure_safe_parent(path: Path, *, create: bool) -> None:
    """Validate the path's ancestors and optionally create missing directories."""
    path = path.absolute()
    if ".." in path.parts:
        raise PermissionError("Unsafe private storage path")
    parents = list(reversed(path.parents))
    if not parents:
        raise PermissionError("Filesystem root is not private storage")
    system_owners, trusted = _trusted_owners(parents[0])
    private_groups: dict[int, bool] = {}
    for parent in parents:
        try:
            info = parent.lstat()
        except FileNotFoundError:
            if not create:
                return
            parent.mkdir(mode=0o700, exist_ok=True)
            info = parent.lstat()
        # System-owned sticky directories such as /tmp protect each trusted
        # child from replacement by other users. The child is checked next.
        protected_shared = info.st_uid in system_owners and info.st_mode & stat.S_ISVTX
        if (
            not stat.S_ISDIR(info.st_mode)
            or getattr(info, "st_file_attributes", 0)
            & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or (sys.platform != "win32" and info.st_uid not in trusted)
        ):
            raise PermissionError("Unsafe private storage parent")
        if sys.platform == "win32" or protected_shared:
            continue
        if info.st_mode & stat.S_IWOTH:
            raise PermissionError("Unsafe private storage parent")
        if info.st_mode & stat.S_IWGRP:
            if info.st_gid not in private_groups:
                private_groups[info.st_gid] = _private_primary_group(
                    os.geteuid(), info.st_gid
                )
            if not private_groups[info.st_gid]:
                raise PermissionError("Unsafe private storage parent")


def _check_private_entry(info: os.stat_result, *, directory: bool) -> None:
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if (
        not expected(info.st_mode)
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        or (
            sys.platform != "win32"
            and (info.st_uid != os.geteuid() or (not directory and info.st_nlink != 1))
        )
    ):
        raise PermissionError("Unsafe private storage entry")


def _secure_fd(fd: int, *, directory: bool, mode: int) -> None:
    info = os.fstat(fd)
    _check_private_entry(info, directory=directory)
    if sys.platform != "win32" and stat.S_IMODE(info.st_mode) != mode:
        os.fchmod(fd, mode)
        if stat.S_IMODE(os.fstat(fd).st_mode) != mode:
            raise PermissionError("Could not enforce private storage permissions")


def ensure_private_dir(path: Path, *, create: bool = True) -> None:
    """Validate a private directory and enforce its permissions."""
    ensure_safe_parent(path, create=create)
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    _check_private_entry(path.lstat(), directory=True)
    if sys.platform != "win32":
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            _secure_fd(fd, directory=True, mode=0o700)
        finally:
            os.close(fd)


@contextmanager
def open_private_file(path: Path) -> Iterator[BinaryIO]:
    """Open a validated regular file and enforce private permissions."""
    _check_private_entry(path.lstat(), directory=False)
    if sys.platform != "win32":
        # A type check before open alone cannot prevent a swapped-in FIFO from blocking.
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        stream = os.fdopen(fd, "rb")
    else:
        stream = path.open("rb")
    with stream:
        _secure_fd(stream.fileno(), directory=False, mode=0o600)
        yield stream


def read_private_bytes(path: Path, limit: int) -> bytes:
    """Read up to one byte beyond the limit so callers can detect overflow."""
    with open_private_file(path) as stream:
        return stream.read(limit + 1)


def validate_private_file(path: Path) -> None:
    """Validate an existing private file while allowing a missing file."""
    try:
        with open_private_file(path):
            pass
    except FileNotFoundError:
        pass


def atomic_write_bytes(
    target: Path,
    data: bytes,
    *,
    mode: int | None = None,
    verify: Callable[[Path], None] | None = None,
    private_export: bool = False,
    preserve_windows_dacl: bool = False,
) -> None:
    """Stage and optionally verify bytes before replacing the target."""
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = None
    committed = False
    try:
        windows = sys.platform == "win32"
        overwrite = windows and preserve_windows_dacl and _windows_export_target(target)
        stage = None
        if overwrite:
            stage = windows_export.create_overwrite_stage(target)
        elif private_export and windows:
            stage = create_export_stage(target.parent)
        if stage is not None:
            temporary, secured = stage
            with secured:
                _write_staged(secured, data, temporary, None)
            if verify is not None:
                verify(temporary)
        else:
            with NamedTemporaryFile(
                dir=target.parent,
                prefix=f".{target.name}.",
                suffix=".tmp",
                delete=False,
            ) as stream:
                temporary = Path(stream.name)
                _write_staged(stream.file, data, temporary, verify)
                _set_final_mode(stream.file, target, mode)
        fd = None
        if sys.platform != "win32":
            fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            if windows and preserve_windows_dacl and not overwrite:
                # Windows rename fails if a destination appeared after staging began.
                temporary.rename(target)
            else:
                os.replace(temporary, target)  # noqa: PTH105  # PY-STYLE-8: Keep the existing replacement call at the commit boundary.
            committed = True
            if fd is not None:
                try:
                    os.fsync(fd)
                except OSError:
                    # The replacement already committed. Do not report an unchanged target.
                    log.warning(
                        "Could not synchronize the directory after atomic replacement"
                    )
        finally:
            if fd is not None:
                _close_directory(fd, committed=committed)
    finally:
        if temporary is not None:
            _remove_staging_file(temporary, committed=committed)


def _windows_export_target(target: Path) -> bool:
    try:
        info = target.lstat()
    except FileNotFoundError:
        return False
    if (
        not stat.S_ISREG(info.st_mode)
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise PermissionError("Cannot preserve permissions on this export destination")
    return True


def _close_directory(fd: int, *, committed: bool) -> None:
    try:
        os.close(fd)
    except OSError:
        if committed:
            log.warning("Could not close the directory after atomic replacement")
        else:
            log.warning("Could not close the directory after a failed replacement")


def _remove_staging_file(temporary: Path, *, committed: bool) -> None:
    try:
        temporary.unlink(missing_ok=True)
    except OSError:
        if not committed:
            raise
        log.warning("Could not clean up the staging file after atomic replacement")


def _write_staged(
    stream: IO[bytes],
    data: bytes,
    temporary: Path,
    verify: Callable[[Path], None] | None,
) -> None:
    stream.write(data)
    stream.flush()
    os.fsync(stream.fileno())
    if verify is not None:
        verify(temporary)


def _set_final_mode(stream: IO[bytes], target: Path, mode: int | None) -> None:
    if sys.platform == "win32":
        return
    # Keep the staging file private until the verified output is ready.
    final_mode = mode
    if final_mode is None and target.exists():
        final_mode = stat.S_IMODE(target.stat().st_mode)
    if final_mode is not None:
        os.fchmod(stream.fileno(), final_mode)
        os.fsync(stream.fileno())
