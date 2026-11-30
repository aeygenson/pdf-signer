"""Detect the host and expose injectable operating system facts."""

import os
import shutil
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class HostOs(StrEnum):
    """Identify the supported desktop operating systems."""

    LINUX = "linux"
    WINDOWS = "windows"
    MACOS = "macos"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class Probe:
    """Collect host facts used to detect installed applications."""

    os: HostOs
    env: Mapping[str, str]
    home: Path
    which: Callable[[str], str | None]
    is_file: Callable[[Path], bool]
    is_dir: Callable[[Path], bool]
    registry: Callable[[str, str, str], str | None]


def current_os(platform: str | None = None) -> HostOs:
    """Map a Python platform name to a desktop operating system."""
    platform = sys.platform if platform is None else platform
    if platform.startswith("linux"):
        return HostOs.LINUX
    if platform == "win32":
        return HostOs.WINDOWS
    if platform == "darwin":
        return HostOs.MACOS
    return HostOs.OTHER


def process_exists(pid: int) -> bool:
    """Check whether a staging file's owner process could still be running."""
    if not 0 < pid <= 0x7FFFFFFF:
        return False
    if sys.platform == "win32":
        return _windows_process_exists(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _windows_process_exists(pid: int) -> bool:
    if sys.platform != "win32":
        return False
    import ctypes  # noqa: PLC0415  # PY-IMP-5: The kernel process query is Windows-only.

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    open_process = kernel.OpenProcess
    open_process.restype = ctypes.c_void_p
    handle = open_process(0x00100000, 0, pid)  # SYNCHRONIZE
    if not handle:
        # ERROR_INVALID_PARAMETER identifies a missing process. For access
        # denied or an unknown result, preserve the staging file.
        return ctypes.get_last_error() != 87
    try:
        result = int(kernel.WaitForSingleObject(ctypes.c_void_p(handle), 0))
        return result != 0
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


def _registry_value(hive: str, key: str, name: str) -> str | None:
    if sys.platform == "win32":
        import winreg  # noqa: PLC0415  # PY-IMP-5: Only Windows provides the registry API.

        roots = {"HKLM": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER}
        if (root := roots.get(hive)) is None:
            return None
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(root, key, access=winreg.KEY_READ | view) as handle:
                    value, _ = winreg.QueryValueEx(handle, name)
            except OSError, ValueError:
                # Missing or unreadable entries may still exist in the other view.
                continue
            if isinstance(value, str) and value:
                return value
    return None


def system_probe() -> Probe:
    """Read current host facts and provide file and registry lookups."""
    return Probe(
        current_os(),
        dict(os.environ),
        Path.home(),
        shutil.which,
        Path.is_file,
        Path.is_dir,
        _registry_value,
    )


def windows_office_locations(probe: Probe) -> tuple[Path, ...]:
    """Return candidate LibreOffice executables in Windows detection order."""
    locations = []
    registered = probe.registry("HKLM", r"SOFTWARE\LibreOffice\UNO\InstallPath", "")
    if registered and (program := Path(registered)).is_absolute():
        locations.append(program / "soffice.exe")
    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        configured = probe.env.get(variable.upper()) or probe.env.get(variable)
        if configured and (base := Path(configured)).is_absolute():
            locations.append(base / "LibreOffice" / "program" / "soffice.exe")
    return tuple(locations)


def macos_office_locations(probe: Probe) -> tuple[Path, ...]:
    """Return candidate LibreOffice executables in macOS detection order."""
    relative = Path("LibreOffice.app") / "Contents" / "MacOS" / "soffice"
    return (Path("/Applications") / relative, probe.home / "Applications" / relative)
