"""Discover an installed LibreOffice converter without starting a process."""

import shutil
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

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


def find_converter(
    *,
    platform: str = sys.platform,
    which: Callable[[str], str | None] = shutil.which,
    is_file: Callable[[Path], bool] = Path.is_file,
    home: Path | None = None,
) -> Converter | None:
    """Find a usable launcher on Linux and leave other platforms to task 9."""
    if platform != "linux":
        return None
    program = which("soffice") or which("libreoffice")
    snap, flatpak_roots = linux_office_locations(home or Path.home())
    if program is not None:
        launcher = Path(program).absolute()
        return Converter(
            str(launcher), kind="snap" if launcher.parent == snap.parent else "native"
        )
    if is_file(snap):
        return Converter(str(snap), kind="snap")
    flatpak = which("flatpak")
    if flatpak and any(
        (root / "app" / _FLATPAK_APP).is_dir() for root in flatpak_roots
    ):
        return Converter(flatpak, ("run", "--command=soffice"), "flatpak")
    return None
