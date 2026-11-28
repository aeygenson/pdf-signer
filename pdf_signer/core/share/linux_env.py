"""Provide injectable local environment probes for Linux sharing."""

import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from shutil import which
from typing import Protocol

from .runner import LaunchStatus, RunResult, launch, run


class HelperRunner(Protocol):
    """Run a short desktop helper."""

    def __call__(self, argv: Sequence[str], *, timeout: float = 2.0) -> RunResult:
        """Return the exit status and captured output."""
        ...


class DesktopLauncher(Protocol):
    """Launch a desktop application with an optional explicit environment."""

    def __call__(
        self, argv: Sequence[str], *, env: Mapping[str, str] | None = None
    ) -> LaunchStatus:
        """Return the immediate launch outcome."""
        ...


@dataclass(frozen=True, slots=True)
class LinuxEnv:
    """Supply local process and filesystem probes."""

    which: Callable[[str], str | None]
    run: HelperRunner
    launch: DesktopLauncher
    data_dirs: tuple[Path, ...]
    home: Path


def system_env() -> LinuxEnv:
    """Read Linux desktop search paths for the current user."""
    home = Path.home()
    data_home = os.environ.get("XDG_DATA_HOME") or str(home / ".local/share")
    data_dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    roots = (
        Path(data_home),
        *(Path(root) for root in data_dirs.split(":") if root),
        home / ".local/share/flatpak/exports/share",
        Path("/var/lib/flatpak/exports/share"),
        Path("/var/lib/snapd/desktop"),
    )
    return LinuxEnv(which, run, launch, tuple(dict.fromkeys(roots)), home)
