"""Find registered Windows chat applications."""

import re
from pathlib import Path
from typing import Final

from pdf_signer.core.platform import Probe

_TELEGRAM_KEY: Final = r"Software\Classes\tg\shell\open\command"
_WHATSAPP_KEY: Final = r"Software\Classes\whatsapp\shell\open\command"


def telegram_exe(probe: Probe) -> Path | None:
    """Find the Telegram executable without using the registry command arguments."""
    command = probe.registry("HKCU", _TELEGRAM_KEY, "")
    if command and (match := re.match(r'^"([^"]+)"', command)):
        exe = Path(match[1])
        if (
            exe.is_absolute()
            and exe.name.lower() == "telegram.exe"
            and probe.is_file(exe)
        ):
            return exe
    if appdata := probe.env.get("APPDATA"):
        exe = Path(appdata) / "Telegram Desktop" / "Telegram.exe"
        if exe.is_absolute() and probe.is_file(exe):
            return exe
    return None


def whatsapp_installed(probe: Probe) -> bool:
    """Check for a registered WhatsApp protocol command."""
    return bool(
        probe.registry("HKCU", _WHATSAPP_KEY, "")
        or probe.registry("HKLM", _WHATSAPP_KEY, "")
    )
