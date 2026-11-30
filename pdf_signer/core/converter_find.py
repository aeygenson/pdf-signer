"""Discover an installed LibreOffice converter without starting a process."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from pdf_signer.core.convert_types import OfficeConverter
from pdf_signer.core.office.libreoffice import LibreOfficeConverter
from pdf_signer.core.platform import (
    HostOs,
    Probe,
    macos_office_locations,
    system_probe,
    windows_office_locations,
)
from pdf_signer.paths import linux_office_locations

_FLATPAK_APP: Final = "org.libreoffice.LibreOffice"


@dataclass(frozen=True, slots=True)
class Converter:
    """Describe a LibreOffice launcher and its optional leading arguments."""

    program: str
    prefix: tuple[str, ...] = ()
    kind: str = "native"

    def argv(self, args: Sequence[str], workdir: Path) -> list[str]:
        """Build argv, granting Flatpak access to the temporary workspace."""
        if self.kind == "flatpak":
            return [
                self.program,
                *self.prefix,
                "--unshare=network",
                f"--filesystem={workdir}",
                _FLATPAK_APP,
                *args,
            ]
        return [self.program, *self.prefix, *args]


def _find_linux_libreoffice(probe: Probe) -> Converter | None:
    program = probe.which("soffice") or probe.which("libreoffice")
    snap, flatpak_roots = linux_office_locations(probe.home)
    if program is not None:
        launcher = Path(program).absolute()
        return Converter(
            str(launcher), kind="snap" if launcher.parent == snap.parent else "native"
        )
    if probe.is_file(snap):
        return Converter(str(snap), kind="snap")
    flatpak = probe.which("flatpak")
    if flatpak and any(
        probe.is_dir(root / "app" / _FLATPAK_APP) for root in flatpak_roots
    ):
        return Converter(flatpak, ("run", "--command=soffice"), "flatpak")
    return None


def find_libreoffice(*, probe: Probe | None = None) -> Converter | None:
    """Find the first installed LibreOffice launcher for the host."""
    probe = probe or system_probe()
    if probe.os is HostOs.LINUX:
        return _find_linux_libreoffice(probe)
    if probe.os is HostOs.WINDOWS:
        locations = windows_office_locations(probe)
    elif probe.os is HostOs.MACOS:
        locations = macos_office_locations(probe)
    else:
        return None
    program = next((path for path in locations if probe.is_file(path)), None)
    return Converter(str(program)) if program is not None else None


def find_converters(
    suffix: str | None = None, *, probe: Probe | None = None
) -> list[OfficeConverter]:
    """List detected converters that can handle the suffix in preference order."""
    if suffix is not None and suffix.lower() not in LibreOfficeConverter.suffixes:
        return []
    launcher = find_libreoffice(probe=probe)
    return [LibreOfficeConverter(launcher)] if launcher is not None else []


def find_converter(
    suffix: str | None = None, *, probe: Probe | None = None
) -> OfficeConverter | None:
    """Return the preferred detected converter for the suffix."""
    return next(iter(find_converters(suffix, probe=probe)), None)


def missing_converter_key(probe: Probe | None = None) -> str:
    """Return the host-specific installation hint key."""
    host = (probe or system_probe()).os
    if host is HostOs.WINDOWS:
        return "convert.missing.windows"
    if host is HostOs.MACOS:
        return "convert.missing.macos"
    return "convert.missing"
