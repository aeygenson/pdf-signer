"""Discover reachable KDE Connect devices and request file transfers."""

import re
from pathlib import Path

from .linux_env import LinuxEnv
from .model import ShareChoice, ShareResult


def phone_choices(env: LinuxEnv) -> tuple[ShareChoice, ...]:
    """Return paired reachable devices with valid identifiers."""
    if not env.which("kdeconnect-cli"):
        return ()
    result = env.run(["kdeconnect-cli", "--list-available", "--id-name-only"])
    if result.returncode != 0:
        return ()
    devices: dict[str, ShareChoice] = {}
    for line in result.stdout.split("\n"):
        parts = line.split(maxsplit=1)
        if len(parts) == 2 and re.fullmatch(r"[A-Za-z0-9_]{1,64}", parts[0]):
            device, name = parts
            label = "".join(char for char in name if char.isprintable()).strip()
            if label:
                devices[device] = ShareChoice(device, label[:60])
    return tuple(devices.values())


def send_to_phone(env: LinuxEnv, path: Path, device: str) -> ShareResult:
    """Transfer the file through the KDE Connect daemon."""
    result = env.run(
        ["kdeconnect-cli", "--device", device, "--share", str(path)], timeout=10
    )
    if result.returncode == 0:
        return ShareResult(ok=True, notice_key="share.notice.sent")
    return ShareResult(ok=False, error_key="share.error.failed")
