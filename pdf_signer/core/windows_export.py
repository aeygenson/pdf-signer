"""Protect a staged Windows export before it contains signature data."""

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import BinaryIO


def prepare_export_permissions(path: Path) -> None:
    """Apply a private DACL, allowing the warning-only policy on FAT volumes."""
    if sys.platform != "win32":
        return
    try:
        _apply_private_acl(path)
    except (OSError, subprocess.SubprocessError) as error:
        if not _is_fat_without_acls(path):
            raise PermissionError("Could not secure the library export") from error


def _system_directory() -> Path:
    if sys.platform != "win32":
        raise OSError("Windows system directory unavailable")
    import ctypes  # noqa: PLC0415  # PY-IMP-5: Only Windows exposes this ctypes API.

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    directory = ctypes.create_unicode_buffer(32768)
    size = kernel.GetSystemDirectoryW(directory, len(directory))
    if not 0 < size < len(directory):
        raise ctypes.WinError(ctypes.get_last_error())
    return Path(directory.value)


def _apply_private_acl(path: Path) -> None:
    system = _system_directory()
    identity = subprocess.run(  # noqa: S603  # PY-SEC-2: Fixed OS tool with separate arguments.
        [system / "whoami.exe", "/user", "/fo", "csv", "/nh"],
        capture_output=True,
        check=True,
        timeout=5,
    ).stdout
    sid = re.search(rb',"(S-1-[0-9]+(?:-[0-9]+)+)"\s*$', identity)
    if sid is None:
        raise PermissionError("Could not identify the export owner")
    subprocess.run(  # noqa: S603  # PY-SEC-2: Fixed OS tool with separate arguments.
        [
            system / "icacls.exe",
            str(path),
            "/inheritance:r",
            "/grant:r",
            f"*{sid[1].decode('ascii')}:F",
        ],
        capture_output=True,
        check=True,
        timeout=5,
    )


def _is_fat_without_acls(path: Path) -> bool:
    if sys.platform != "win32":
        return False
    import ctypes  # noqa: PLC0415  # PY-IMP-5: Only Windows exposes volume ACL flags.

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    volume = ctypes.create_unicode_buffer(32768)
    if not kernel.GetVolumePathNameW(
        ctypes.c_wchar_p(str(path.resolve(strict=True))), volume, len(volume)
    ):
        return False
    flags = ctypes.c_uint32()
    filesystem = ctypes.create_unicode_buffer(32)
    return (
        bool(
            kernel.GetVolumeInformationW(
                volume,
                None,
                0,
                None,
                None,
                ctypes.byref(flags),
                filesystem,
                len(filesystem),
            )
        )
        and not flags.value & 0x00000008  # FILE_PERSISTENT_ACLS
        and filesystem.value.upper() in {"FAT", "FAT32", "EXFAT"}
    )


def open_exclusive_export(path: Path) -> BinaryIO:
    """Reject any pre-existing reader of the empty file before writing bytes."""
    if sys.platform != "win32":
        raise OSError("Windows exclusive file open unavailable")
    import ctypes  # noqa: PLC0415  # PY-IMP-5: Only Windows exposes this ctypes API.
    import msvcrt  # noqa: PLC0415  # PY-IMP-5: Only Windows provides CRT handle conversion.

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.restype = ctypes.c_void_p
    handle = create(ctypes.c_wchar_p(str(path)), 0x40000000, 0, None, 3, 0x80, None)
    if not handle or handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_WRONLY | os.O_BINARY)
    except OSError:
        kernel.CloseHandle(ctypes.c_void_p(handle))
        raise
    return os.fdopen(fd, "wb")
