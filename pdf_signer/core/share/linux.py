"""Provide the Linux implementation of the share backend."""

from pathlib import Path

from .linux_env import LinuxEnv, system_env
from .linux_files import evernote_web, show_in_folder, whatsapp_web, yahoo_web
from .linux_mail import MailHandler, default_mail, launch_mail
from .linux_phone import phone_choices, send_to_phone
from .linux_telegram import telegram_command, telegram_prefix
from .model import ShareResult, ShareTarget, TargetId
from .runner import LaunchStatus


class LinuxBackend:
    """Probe desktop integrations and dispatch share operations."""

    def __init__(self, env: LinuxEnv | None = None) -> None:
        """Keep injected probes and defer reading the system environment."""
        self._env = env
        self._mail: MailHandler | None = None
        self._telegram: tuple[str, ...] = ()
        self._phones: tuple[str, ...] = ()

    def targets(self) -> list[ShareTarget]:
        """Refresh the commands and choices for the current desktop."""
        if self._env is None:
            self._env = system_env()
        env = self._env
        self._mail = default_mail(env)
        self._telegram = telegram_prefix(env)
        phones = phone_choices(env)
        self._phones = tuple(phone.id for phone in phones)
        web_available = bool(env.which("xdg-open"))
        return [
            ShareTarget(TargetId.MAIL, "share.mail", available=self._mail is not None),
            ShareTarget(
                TargetId.TELEGRAM, "share.telegram", available=bool(self._telegram)
            ),
            ShareTarget(
                TargetId.WHATSAPP_WEB,
                "share.whatsapp_web",
                available=web_available,
                hint_key="share.hint.whatsapp",
            ),
            ShareTarget(
                TargetId.EVERNOTE_WEB,
                "share.evernote_web",
                available=web_available,
                hint_key="share.hint.evernote",
            ),
            ShareTarget(
                TargetId.YAHOO_WEB,
                "share.yahoo_web",
                available=web_available,
                hint_key="share.hint.yahoo",
            ),
            ShareTarget(
                TargetId.PHONE, "share.phone", available=bool(phones), choices=phones
            ),
            ShareTarget(
                TargetId.SHOW_IN_FOLDER,
                "share.show_in_folder",
                available=True,
                hint_key="share.hint.webmail" if self._mail is None else None,
            ),
        ]

    def share(self, target_id: str, path: Path, choice: str | None) -> ShareResult:
        """Execute the selected action using the latest local probe."""
        env = self._env
        if env is None:
            return ShareResult(ok=False, error_key="share.error.unavailable")
        if target_id == TargetId.SHOW_IN_FOLDER:
            return show_in_folder(env, path)
        if target_id == TargetId.WHATSAPP_WEB:
            return whatsapp_web(env, path)
        if target_id == TargetId.EVERNOTE_WEB:
            return evernote_web(env, path)
        if target_id == TargetId.YAHOO_WEB:
            return yahoo_web(env, path)
        if target_id == TargetId.PHONE:
            device = choice or next(iter(self._phones), None)
            if device in self._phones and device is not None:
                return send_to_phone(env, path, device)
        if target_id == TargetId.MAIL and self._mail is not None:
            status = launch_mail(env, self._mail, path)
        elif target_id == TargetId.TELEGRAM and self._telegram:
            status = env.launch(telegram_command(self._telegram, path))
        else:
            return ShareResult(ok=False, error_key="share.error.unavailable")
        if status == LaunchStatus.STARTED:
            return ShareResult(ok=True)
        return ShareResult(ok=False, error_key="share.error.failed")
