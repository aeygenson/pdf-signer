"""Discover Telegram Desktop installations and build attachment commands."""

from pathlib import Path
from typing import Final

from .linux_env import LinuxEnv

_SYSTEM_FLATPAK: Final = Path("/var/lib/flatpak")


def telegram_prefix(env: LinuxEnv) -> tuple[str, ...]:
    """Return the highest-priority installed Telegram launch prefix."""
    executable = env.which("telegram-desktop")
    if executable:
        # Snap entry points are symlinks to snap itself. Keep the entry point.
        if executable.startswith(("/snap/bin/", "/var/lib/snapd/snap/bin/")):
            return (executable, "-sendpath")
        return ("telegram-desktop", "-sendpath")
    if env.which("flatpak") and any(
        (root / "app/org.telegram.desktop").is_dir()
        for root in (env.home / ".local/share/flatpak", _SYSTEM_FLATPAK)
    ):
        return (
            "flatpak",
            "run",
            "--file-forwarding",
            "org.telegram.desktop",
            "-sendpath",
            "@@",
        )
    return ()


def telegram_command(prefix: tuple[str, ...], path: Path) -> list[str]:
    """Forward the file to the detected Telegram installation."""
    if prefix[-1:] == ("@@",):
        return [*prefix, str(path), "@@"]
    return [*prefix, str(path)]
