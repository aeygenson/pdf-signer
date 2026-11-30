"""Provide injectable system operations for desktop sharing."""

import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from pdf_signer.core.platform import Probe, system_probe

from .linux_env import HelperRunner
from .macos_files import OPEN
from .runner import LaunchStatus, launch, run


class HostLauncher(Protocol):
    """Launch a desktop application with the platform runner."""

    def __call__(
        self, argv: Sequence[str], *, ignore_exit_code: bool = False
    ) -> LaunchStatus:
        """Return the immediate launch outcome."""
        ...


@dataclass(frozen=True, slots=True)
class HostEnv:
    """Supply the host facts and operations a share backend needs."""

    probe: Probe
    run: HelperRunner
    launch: HostLauncher
    open_url: Callable[[str], bool]
    python: str


def _open_url(url: str) -> bool:
    if sys.platform == "win32":
        try:
            os.startfile(url)  # noqa: S606  # PY-SEC-2: Share targets supply fixed URLs.
        except OSError:
            return False
        else:
            return True
    if sys.platform == "darwin":
        return launch([OPEN, url]) == LaunchStatus.STARTED
    return False


def system_host_env(probe: Probe | None = None) -> HostEnv:
    """Wire the system probes and desktop launcher."""
    return HostEnv(
        system_probe() if probe is None else probe,
        run,
        launch,
        _open_url,
        sys.executable,
    )
