"""Resolve the system's default attachment-capable mail handler."""

import configparser
import os
import re
import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import Final
from urllib.parse import quote

from .linux_env import LinuxEnv
from .runner import LaunchStatus

_BROWSERS: Final = frozenset(
    {
        "firefox",
        "chromium",
        "chromium-browser",
        "google-chrome",
        "brave-browser",
        "vivaldi",
        "opera",
        "microsoft-edge",
        "epiphany",
        "falkon",
        "librewolf",
    }
)
_COMPOSERS: Final = frozenset({"thunderbird", "icedove", "betterbird"})
_FLATPAK_COMPOSERS: Final = frozenset(
    {"org.mozilla.Thunderbird", "eu.betterbird.Betterbird"}
)


@dataclass(frozen=True, slots=True)
class MailHandler:
    """Describe a default with a pinned xdg-email route or compose prefix."""

    compose: tuple[str, ...] = ()
    mailer: str | None = None


class _DesktopParser(configparser.ConfigParser):
    def optionxform(self, optionstr: str) -> str:
        """Preserve desktop-entry key case."""
        return optionstr


def _desktop_entry(desktop_id: str, roots: tuple[Path, ...]) -> dict[str, str]:
    if not re.fullmatch(r"[\w.-]+\.desktop", desktop_id):
        return {}
    nested = desktop_id.replace("-", "/")
    names = (
        (desktop_id, nested)
        if all(part not in {"", ".", ".."} for part in nested.split("/"))
        else (desktop_id,)
    )
    for root in roots:
        for name in names:
            path = root / "applications" / name
            parser = _DesktopParser(interpolation=None, strict=False)
            try:
                loaded = parser.read(path, encoding="utf-8")
            except configparser.Error, UnicodeError:
                return {}
            if loaded:
                return (
                    dict(parser["Desktop Entry"]) if "Desktop Entry" in parser else {}
                )
    return {}


def _compose_prefix(argv: list[str]) -> tuple[str, ...]:
    program, *args = argv
    name = Path(program).name.lower()
    if name in _COMPOSERS:
        return (program,)
    if name == "snap" and len(args) >= 2 and args[0] == "run" and args[1] in _COMPOSERS:
        return (program, *args[:2])
    if name == "flatpak" and "run" in args:
        for index, arg in enumerate(args):
            if arg in _FLATPAK_COMPOSERS and index > args.index("run"):
                # Mailto desktop entries can force a URL-only command.
                return (
                    program,
                    *(
                        option
                        for option in args[:index]
                        if option
                        not in {
                            "--file-forwarding",
                            "--command=thunderbird",
                            "--command=betterbird",
                        }
                    ),
                    arg,
                )
    return ()


def default_mail(env: LinuxEnv) -> MailHandler | None:
    """Read the current desktop entry and exclude webmail handlers."""
    result = env.run(["xdg-mime", "query", "default", "x-scheme-handler/mailto"])
    if result.returncode != 0:
        return None
    entry = _desktop_entry(result.stdout.strip(), env.data_dirs)
    command = entry.get("Exec", "")
    try:
        argv = shlex.split(command)
    except ValueError:
        return None
    if (
        not argv
        or entry.get("Hidden", "").lower() == "true"
        or "WebBrowser" in entry.get("Categories", "").split(";")
        or {"x-scheme-handler/http", "x-scheme-handler/https"}.intersection(
            entry.get("MimeType", "").split(";")
        )
        or "--app=" in command
        or any(Path(arg).name.lower() in _BROWSERS for arg in argv)
    ):
        return None
    program = env.which(argv[0])
    if program is None:
        return None
    compose = _compose_prefix(argv)
    if compose:
        return MailHandler(compose=compose)
    # xdg-email evaluates MAILER as a shell fragment and splits it on colons.
    # Only bind simple native URI handlers with a literal executable path.
    if (
        argv[1:] not in (["%u"], ["%U"])
        or Path(program).name not in {"kmail", "evolution"}
        or not re.fullmatch(r"/[A-Za-z0-9_./+-]+", program)
        or not env.which("xdg-email")
    ):
        return None
    return MailHandler(mailer=program)


def mail_command(handler: MailHandler, path: Path) -> list[str]:
    """Build an attachment command for the resolved default mail application."""
    if handler.compose:
        # Compose decodes bare values. Keep the URI under literal quotes so
        # encoded commas and quotes survive until the attachment is opened.
        subject = quote(path.name, safe="")
        return [
            *handler.compose,
            "-compose",
            f"subject={subject},attachment='{path.as_uri()}'",
        ]
    return ["xdg-email", "--utf8", "--subject", path.name, "--attach", str(path)]


def launch_mail(env: LinuxEnv, handler: MailHandler, path: Path) -> LaunchStatus:
    """Prevent xdg-email from substituting an environment or desktop profile."""
    command = mail_command(handler, path)
    if handler.mailer is None:
        return env.launch(command)
    return env.launch(command, env={**os.environ, "MAILER": handler.mailer})
