"""Coordinate short filesystem operations without leaving a guard file."""

import os
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def directory_lock(path: Path, deadline: float) -> Iterator[None]:
    """Serialize marker inspection and replacement until a monotonic deadline."""
    lock = _windows_lock if sys.platform == "win32" else _posix_lock
    with lock(path, deadline):
        yield


@contextmanager
def _posix_lock(path: Path, deadline: float) -> Iterator[None]:
    if sys.platform == "win32":
        raise OSError("POSIX directory locking unavailable")
    import fcntl  # noqa: PLC0415  # PY-IMP-5: POSIX provides directory flock.

    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Library directory is busy") from error
                time.sleep(min(0.02, remaining))
            else:
                break
        yield
    finally:
        os.close(fd)


@contextmanager
def _windows_lock(path: Path, deadline: float) -> Iterator[None]:
    if sys.platform != "win32":
        raise OSError("Windows directory locking unavailable")
    import ctypes  # noqa: PLC0415  # PY-IMP-5: Named mutexes are Windows-only.

    info = path.stat()
    name = f"Global\\PDFSigner-{info.st_dev:x}-{info.st_ino:x}"
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateMutexW
    create.restype = ctypes.c_void_p
    handle = create(None, 0, ctypes.c_wchar_p(name))
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    mutex = ctypes.c_void_p(handle)
    try:
        milliseconds = max(0, int((deadline - time.monotonic()) * 1000))
        outcome = kernel.WaitForSingleObject(mutex, milliseconds)
        if outcome == 258:  # WAIT_TIMEOUT
            raise TimeoutError("Library directory is busy")
        if outcome not in (0, 128):  # WAIT_OBJECT_0 or WAIT_ABANDONED
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            yield
        finally:
            kernel.ReleaseMutex(mutex)
    finally:
        kernel.CloseHandle(mutex)
