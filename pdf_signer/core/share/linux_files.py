"""Reveal local files and prepare attachments for web targets."""

import logging
from pathlib import Path
from typing import Final

from .linux_env import LinuxEnv
from .model import ShareResult
from .runner import LaunchStatus

_log = logging.getLogger(__name__)

WHATSAPP_URL: Final = "https://web.whatsapp.com/"
EVERNOTE_URL: Final = "https://www.evernote.com/client/web"
YAHOO_URL: Final = "https://mail.yahoo.com/"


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


def web_target(
    env: LinuxEnv, path: Path, url: str, hint_key: str, name: str
) -> ShareResult:
    """Open the web target and request a clipboard copy of the revealed file."""
    if env.launch(["xdg-open", url]) != LaunchStatus.STARTED:
        return ShareResult(ok=False, error_key="share.error.failed")
    if not show_in_folder(env, path).ok:
        _log.debug("Could not reveal file for %s", name)
    return ShareResult(ok=True, copy_file=True, notice_key=hint_key)


def whatsapp_web(env: LinuxEnv, path: Path) -> ShareResult:
    """Open WhatsApp Web and prepare the local file for the user to attach."""
    return web_target(env, path, WHATSAPP_URL, "share.hint.whatsapp", "WhatsApp Web")


def evernote_web(env: LinuxEnv, path: Path) -> ShareResult:
    """Open Evernote Web and prepare the local file for the user to attach."""
    return web_target(env, path, EVERNOTE_URL, "share.hint.evernote", "Evernote Web")


def yahoo_web(env: LinuxEnv, path: Path) -> ShareResult:
    """Open Yahoo Mail and prepare the local file for the user to attach."""
    return web_target(env, path, YAHOO_URL, "share.hint.yahoo", "Yahoo Mail")
