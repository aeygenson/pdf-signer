"""Reveal files in Explorer and prepare attachments for URL targets."""

import logging
from pathlib import Path

from .host_env import HostEnv
from .model import ShareResult
from .runner import LaunchStatus

_log = logging.getLogger(__name__)


def explorer_exe(env: HostEnv) -> Path | None:
    """Find Explorer under the Windows system root."""
    root = env.probe.env.get("SYSTEMROOT") or env.probe.env.get("SystemRoot")
    if root:
        exe = Path(root) / "explorer.exe"
        if exe.is_absolute() and env.probe.is_file(exe):
            return exe
    return None


def show_in_folder(env: HostEnv, path: Path) -> ShareResult:
    """Start Explorer with the file selected."""
    exe = explorer_exe(env)
    if exe is not None:
        status = env.launch([str(exe), "/select,", str(path)], ignore_exit_code=True)
        if status == LaunchStatus.STARTED:
            return ShareResult(ok=True)
    return ShareResult(ok=False, error_key="share.error.failed")


def web_target(env: HostEnv, path: Path, url: str, hint_key: str) -> ShareResult:
    """Open a fixed URL and make the local file available to paste."""
    if not env.open_url(url):
        return ShareResult(ok=False, error_key="share.error.failed")
    if not show_in_folder(env, path).ok:
        _log.debug("Could not reveal file for URL share target")
    return ShareResult(ok=True, copy_file=True, notice_key=hint_key)
