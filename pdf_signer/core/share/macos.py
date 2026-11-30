"""Discover and dispatch macOS sharing actions."""

from pathlib import Path
from typing import Final

from .host_env import HostEnv
from .linux_files import EVERNOTE_URL, WHATSAPP_URL, YAHOO_URL
from .macos_bridge import MAIL_SERVICE, MacBridge
from .macos_files import find_app, launch_app, show_in_folder, web_target
from .model import ShareChoice, ShareResult, ShareTarget, TargetId
from .runner import LaunchStatus

_WEB_TARGETS: Final = (
    (TargetId.WHATSAPP_WEB, "share.whatsapp_web", WHATSAPP_URL, "share.hint.whatsapp"),
    (TargetId.EVERNOTE_WEB, "share.evernote_web", EVERNOTE_URL, "share.hint.evernote"),
    (TargetId.YAHOO_WEB, "share.yahoo_web", YAHOO_URL, "share.hint.yahoo"),
)
_UNAVAILABLE: Final = ShareResult(ok=False, error_key="share.error.unavailable")
_FAILED: Final = ShareResult(ok=False, error_key="share.error.failed")


class MacBackend:
    """Probe integrations for the active PDF and dispatch its share action."""

    def __init__(self, env: HostEnv, bridge: MacBridge | None) -> None:
        """Store injected operations and defer discovery."""
        self._env = env
        self._bridge = bridge
        self._mail = False
        self._choices: tuple[ShareChoice, ...] = ()
        self._apps: dict[str, Path | None] = {}

    def targets(self, path: Path | None = None) -> list[ShareTarget]:
        """Refresh the integrations for a saved document when supplied."""
        bridge = self._bridge
        self._mail = False
        self._choices = ()
        if bridge is not None and path is not None:
            self._mail = bridge.default_mail_bundle() in (
                None,
                "com.apple.mail",
            ) and bridge.mail_usable(path)
            self._choices = tuple(
                ShareChoice(service.id, service.title)
                for service in bridge.services(path)
            )
        probe = self._env.probe
        self._apps = {
            TargetId.TELEGRAM: find_app(probe, "Telegram.app"),
            TargetId.WHATSAPP: find_app(probe, "WhatsApp.app"),
        }
        return [
            ShareTarget(TargetId.MAIL, "share.mail", available=self._mail),
            ShareTarget(
                TargetId.SHARE_SHEET,
                "share.system_share",
                available=bool(self._choices),
                choices=self._choices,
            ),
            ShareTarget(
                TargetId.TELEGRAM,
                "share.telegram",
                available=self._apps[TargetId.TELEGRAM] is not None,
            ),
            ShareTarget(
                TargetId.WHATSAPP,
                "share.whatsapp",
                available=self._apps[TargetId.WHATSAPP] is not None,
            ),
            *(
                ShareTarget(target, label, available=True, hint_key=hint)
                for target, label, _, hint in _WEB_TARGETS
            ),
            ShareTarget(
                TargetId.SHOW_IN_FOLDER,
                "share.show_in_folder",
                available=True,
                hint_key=None if self._mail else "share.hint.webmail",
            ),
        ]

    def share(self, target_id: str, path: Path, choice: str | None) -> ShareResult:
        """Execute a target validated against the latest discovery."""
        if target_id == TargetId.SHARE_SHEET:
            selected = (
                next(iter(self._choices), None)
                if (choice is None and len(self._choices) == 1)
                else next((item for item in self._choices if item.id == choice), None)
            )
            if selected is None:
                return _UNAVAILABLE
            return self._perform(selected.id, path, None)
        if choice is not None:
            return _UNAVAILABLE
        if target_id == TargetId.MAIL and self._mail:
            return self._perform(MAIL_SERVICE, path, path.name)
        if target_id == TargetId.SHOW_IN_FOLDER:
            return show_in_folder(self._env, path)
        for target, _, url, hint in _WEB_TARGETS:
            if target_id == target:
                return web_target(self._env, path, url, hint)
        if (app := self._apps.get(target_id)) is not None:
            if launch_app(self._env, app, path) == LaunchStatus.STARTED:
                return ShareResult(ok=True)
            return _FAILED
        return _UNAVAILABLE

    def _perform(self, service_id: str, path: Path, subject: str | None) -> ShareResult:
        if self._bridge is not None and self._bridge.perform(service_id, path, subject):
            return ShareResult(ok=True)
        return _FAILED
