"""Reveal local files and prepare attachments for WhatsApp Web."""

import logging
from pathlib import Path

from .linux_env import LinuxEnv
from .model import ShareResult
from .runner import LaunchStatus

_log = logging.getLogger(__name__)


def show_in_folder(env: LinuxEnv, path: Path) -> ShareResult:
    """Select the file through D-Bus or open its containing directory."""
    if env.which("gdbus"):
        result = env.run(
            [
                "gdbus",
                "call",
                "--session",
                "--timeout",
                "2",
                "--dest",
                "org.freedesktop.FileManager1",
                "--object-path",
                "/org/freedesktop/FileManager1",
                "--method",
                "org.freedesktop.FileManager1.ShowItems",
                f"['{path.as_uri()}']",
                "",
            ],
            timeout=4,
        )
        if result.returncode == 0:
            return ShareResult(ok=True)
    if env.launch(["xdg-open", str(path.parent)]) == LaunchStatus.STARTED:
        return ShareResult(ok=True)
    return ShareResult(ok=False, error_key="share.error.failed")


def whatsapp_web(env: LinuxEnv, path: Path) -> ShareResult:
    """Open WhatsApp Web and prepare the local file for the user to attach."""
    if env.launch(["xdg-open", "https://web.whatsapp.com/"]) != LaunchStatus.STARTED:
        return ShareResult(ok=False, error_key="share.error.failed")
    if not show_in_folder(env, path).ok:
        _log.debug("Could not reveal file for WhatsApp Web")
    return ShareResult(ok=True, copy_file=True, notice_key="share.hint.whatsapp")
