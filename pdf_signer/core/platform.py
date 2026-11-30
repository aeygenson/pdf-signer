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
