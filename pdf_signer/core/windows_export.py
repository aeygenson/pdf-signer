"""Create a Windows export stage with its final access permissions."""

import ctypes
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from secrets import token_hex
from typing import BinaryIO, cast

_SE_FILE_OBJECT = 1
_DACL_SECURITY_INFORMATION = 4
_SDDL_REVISION = 1
_GENERIC_WRITE = 0x40000000
_READ_CONTROL = 0x00020000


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


def create_overwrite_stage(target: Path) -> tuple[Path, BinaryIO]:
    """Create an empty stage and check its DACL against the destination's."""
    if sys.platform != "win32":
        raise OSError("Windows export staging unavailable")
    import msvcrt  # noqa: PLC0415  # PY-IMP-5: Only Windows provides CRT handles.

    path = target.parent / f".pdf-signer-{token_hex(16)}.tmp"
    with _file_descriptor(ctypes.c_wchar_p(str(target))) as descriptor:
        expected = _dacl_signature(descriptor)
        stream = _create_stage(path, None, descriptor=descriptor)
    try:
        handle = ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno()))
        with _file_descriptor(handle) as actual:
            if _dacl_signature(actual) != expected:
                raise PermissionError("Could not preserve the destination DACL")
    except OSError:
        stream.close()
        path.unlink(missing_ok=True)
        raise
    return path, stream


@contextmanager
def _file_descriptor(
    file: ctypes.c_wchar_p | ctypes.c_void_p,
) -> Iterator[int]:
    if sys.platform != "win32":
        raise OSError("Windows security descriptors unavailable")
    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    get_security = (
        advapi.GetNamedSecurityInfoW
        if isinstance(file, ctypes.c_wchar_p)
        else advapi.GetSecurityInfo
    )
    descriptor = ctypes.c_void_p()
    status = get_security(
        file,
        _SE_FILE_OBJECT,
        _DACL_SECURITY_INFORMATION,
        None,
        None,
        None,
        None,
        ctypes.byref(descriptor),
    )
    if status:
        raise ctypes.WinError(status)
    try:
        if descriptor.value is None:
            raise PermissionError("Missing destination security descriptor")
        yield descriptor.value
    finally:
        ctypes.WinDLL("kernel32").LocalFree(descriptor)


def _dacl_signature(descriptor: int) -> str:
    if sys.platform != "win32":
        raise OSError("Windows security descriptors unavailable")
    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    sddl = ctypes.c_wchar_p()
    if not advapi.ConvertSecurityDescriptorToStringSecurityDescriptorW(
        ctypes.c_void_p(descriptor),
        _SDDL_REVISION,
        _DACL_SECURITY_INFORMATION,
        ctypes.byref(sddl),
        None,
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        value = sddl.value
        if value is None or not value.startswith("D:"):
            raise PermissionError("Missing destination DACL")
        flags, separator, aces = value[2:].partition("(")
        # Compare access entries and protection, ignoring auto-inheritance metadata.
        return flags.replace("AI", "").replace("AR", "") + separator + aces
    finally:
        ctypes.WinDLL("kernel32").LocalFree(ctypes.cast(sddl, ctypes.c_void_p))


def _system_directory() -> Path:
    if sys.platform != "win32":
        raise OSError("Windows system directory unavailable")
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


def _create_stage(
    path: Path, sid: str | None, *, descriptor: int | None = None
) -> BinaryIO:
    if sys.platform != "win32":
        raise OSError("Windows export staging unavailable")
    import msvcrt  # noqa: PLC0415  # PY-IMP-5: Only Windows provides CRT handle conversion.

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = (
        _create_handle(path, sid)
        if descriptor is None
        else _create_handle(path, sid, destination_descriptor=descriptor)
    )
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


def _create_handle(
    path: Path, sid: str | None, *, destination_descriptor: int | None = None
) -> int:
    if sys.platform != "win32":
        raise OSError("Windows export staging unavailable")

    class SecurityAttributes(ctypes.Structure):
        _fields_ = [
            ("length", ctypes.c_uint32),
            ("descriptor", ctypes.c_void_p),
            ("inheritable_handle", ctypes.c_int),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    descriptor = ctypes.c_void_p()
    if sid is not None:
        advapi = ctypes.WinDLL("advapi32", use_last_error=True)
        # The protected DACL grants full access only to the current user SID.
        if not advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            ctypes.c_wchar_p(f"O:{sid}D:P(A;;FA;;;{sid})"),
            _SDDL_REVISION,
            ctypes.byref(descriptor),
            None,
        ):
            raise ctypes.WinError(ctypes.get_last_error())
    security = destination_descriptor or descriptor.value
    attributes = (
        SecurityAttributes(ctypes.sizeof(SecurityAttributes), security, 0)
        if security is not None
        else None
    )
    try:
        create = kernel.CreateFileW
        create.restype = ctypes.c_void_p
        handle = create(
            ctypes.c_wchar_p(str(path)),
            _GENERIC_WRITE
            | (_READ_CONTROL if destination_descriptor is not None else 0),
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
