"""Provide the Windows implementation of the share backend."""

from pathlib import Path

from .host_env import HostEnv
from .linux_files import EVERNOTE_URL, WHATSAPP_URL, YAHOO_URL
from .model import ShareResult, ShareTarget, TargetId
from .runner import LaunchStatus
from .windows_apps import telegram_exe, whatsapp_installed
from .windows_files import show_in_folder, web_target
from .windows_mail import launch_mail, mapi_client


class WindowsBackend:
    """Probe desktop integrations and dispatch Windows share operations."""

    def __init__(self, env: HostEnv) -> None:
        """Keep the environment and defer discovery to the share worker."""
        self._env = env
        self._mail = False
        self._telegram: Path | None = None
        self._whatsapp = False

    def targets(self) -> list[ShareTarget]:
        """Refresh the registered desktop integrations."""
        probe = self._env.probe
        self._mail = mapi_client(probe)
        self._telegram = telegram_exe(probe)
        self._whatsapp = whatsapp_installed(probe)
        return [
            ShareTarget(TargetId.MAIL, "share.mail", available=self._mail),
            ShareTarget(
                TargetId.TELEGRAM,
                "share.telegram",
                available=self._telegram is not None,
            ),
            ShareTarget(TargetId.WHATSAPP, "share.whatsapp", available=self._whatsapp),
            ShareTarget(
                TargetId.WHATSAPP_WEB,
                "share.whatsapp_web",
                available=True,
                hint_key="share.hint.whatsapp",
            ),
            ShareTarget(
                TargetId.EVERNOTE_WEB,
                "share.evernote_web",
                available=True,
                hint_key="share.hint.evernote",
            ),
            ShareTarget(
                TargetId.YAHOO_WEB,
                "share.yahoo_web",
                available=True,
                hint_key="share.hint.yahoo",
            ),
            ShareTarget(
                TargetId.SHOW_IN_FOLDER,
                "share.show_in_folder",
                available=True,
                hint_key=None if self._mail else "share.hint.webmail",
            ),
        ]

    def share(self, target_id: str, path: Path, choice: str | None) -> ShareResult:
        """Execute the action using the latest discovery results."""
        if choice is not None:
            return ShareResult(ok=False, error_key="share.error.unavailable")
        env = self._env
        if target_id == TargetId.SHOW_IN_FOLDER:
            return show_in_folder(env, path)
        if target_id == TargetId.WHATSAPP_WEB:
            return web_target(env, path, WHATSAPP_URL, "share.hint.whatsapp")
        if target_id == TargetId.EVERNOTE_WEB:
            return web_target(env, path, EVERNOTE_URL, "share.hint.evernote")
        if target_id == TargetId.YAHOO_WEB:
            return web_target(env, path, YAHOO_URL, "share.hint.yahoo")
        if target_id == TargetId.WHATSAPP and self._whatsapp:
            return web_target(env, path, "whatsapp:", "share.hint.whatsapp_app")
        if target_id == TargetId.MAIL and self._mail:
            status = launch_mail(env, path)
        elif target_id == TargetId.TELEGRAM and self._telegram is not None:
            status = env.launch([str(self._telegram), "-sendpath", str(path)])
        else:
            return ShareResult(ok=False, error_key="share.error.unavailable")
        if status == LaunchStatus.STARTED:
            return ShareResult(ok=True)
        return ShareResult(ok=False, error_key="share.error.failed")
