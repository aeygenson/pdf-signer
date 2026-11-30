"""Open files and fixed web targets using Launch Services."""

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Final

from pdf_signer.core.platform import Probe

from .model import ShareResult
from .runner import LaunchStatus

if TYPE_CHECKING:
    from .host_env import HostEnv

OPEN: Final = "/usr/bin/open"
_log = logging.getLogger(__name__)


def show_in_folder(env: HostEnv, path: Path) -> ShareResult:
    """Reveal the absolute file path in Finder."""
    if path.is_absolute() and env.launch([OPEN, "-R", "--", str(path)]) == (
        LaunchStatus.STARTED
    ):
        return ShareResult(ok=True)
    return ShareResult(ok=False, error_key="share.error.failed")


def web_target(env: HostEnv, path: Path, url: str, hint_key: str) -> ShareResult:
    """Open the website and prepare the file to paste or drag."""
    if not env.open_url(url):
        return ShareResult(ok=False, error_key="share.error.failed")
    if not show_in_folder(env, path).ok:
        _log.debug("Could not reveal file for URL share target")
    return ShareResult(ok=True, copy_file=True, notice_key=hint_key)


def find_app(probe: Probe, name: str) -> Path | None:
    """Find an application bundle in the system or user Applications folder."""
    return next(
        (
            folder / name
            for folder in (Path("/Applications"), probe.home / "Applications")
            if probe.is_dir(folder / name)
        ),
        None,
    )


def launch_app(env: HostEnv, app: Path, path: Path) -> LaunchStatus:
    """Hand the file to the selected application bundle."""
    return env.launch([OPEN, "-a", str(app), "--", str(path)])
