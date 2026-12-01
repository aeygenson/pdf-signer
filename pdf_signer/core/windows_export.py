"""Create a Windows export stage with its final access permissions."""

import os
import re
import subprocess
import sys
from pathlib import Path
from secrets import token_hex
from typing import BinaryIO, cast


def create_export_stage(directory: Path) -> tuple[Path, BinaryIO]:
    """Create a unique stage with a protected DACL, except on known FAT volumes."""
    if sys.platform != "win32":
        raise OSError("Windows export staging unavailable")
    path = directory / f".pdf-signer-{token_hex(16)}.tmp"
    try:
        sid = None if _is_fat_without_acls(directory) else _current_user_sid()
        return path, _create_stage(path, sid)
    except (OSError, subprocess.SubprocessError) as error:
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


def _current_user_sid() -> str:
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
    return sid[1].decode("ascii")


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


def _create_stage(path: Path, sid: str | None) -> BinaryIO:
    if sys.platform != "win32":
        raise OSError("Windows export staging unavailable")
    import ctypes  # noqa: PLC0415  # PY-IMP-5: Only Windows exposes this ctypes API.
    import msvcrt  # noqa: PLC0415  # PY-IMP-5: Only Windows provides CRT handle conversion.

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = _create_handle(path, sid)
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_WRONLY | os.O_BINARY)
    except OSError:
        kernel.CloseHandle(ctypes.c_void_p(handle))
        path.unlink(missing_ok=True)
        raise
    try:
        return os.fdopen(fd, "wb")
    except OSError:
        os.close(fd)
        path.unlink(missing_ok=True)
        raise


def _create_handle(path: Path, sid: str | None) -> int:
    if sys.platform != "win32":
        raise OSError("Windows export staging unavailable")
    import ctypes  # noqa: PLC0415  # PY-IMP-5: Only Windows exposes this ctypes API.

    class SecurityAttributes(ctypes.Structure):
        _fields_ = [
            ("length", ctypes.c_uint32),
            ("descriptor", ctypes.c_void_p),
            ("inheritable_handle", ctypes.c_int),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    descriptor = ctypes.c_void_p()
    attributes = None
    if sid is not None:
        advapi = ctypes.WinDLL("advapi32", use_last_error=True)
        # The protected DACL grants full access only to the current user SID.
        if not advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            ctypes.c_wchar_p(f"O:{sid}D:P(A;;FA;;;{sid})"),
            1,
            ctypes.byref(descriptor),
            None,
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        attributes = SecurityAttributes(
            ctypes.sizeof(SecurityAttributes), descriptor, 0
        )
    try:
        create = kernel.CreateFileW
        create.restype = ctypes.c_void_p
        handle = create(
            ctypes.c_wchar_p(str(path)),
            0x40000000,
            0,
            ctypes.byref(attributes) if attributes is not None else None,
            1,  # CREATE_NEW
            0x80,  # FILE_ATTRIBUTE_NORMAL
            None,
        )
        if not handle or handle == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        return cast("int", handle)
    finally:
        if descriptor.value is not None:
            kernel.LocalFree(descriptor)
