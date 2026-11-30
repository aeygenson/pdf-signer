"""Detect native Word and Pages installations without launching them."""

from pathlib import Path
from typing import Final

from pdf_signer.core.convert_types import OfficeConverter
from pdf_signer.core.platform import HostOs, Probe

from .mac_cleanup import OSASCRIPT
from .pages_macos import PagesConverter
from .word_macos import WordMacConverter, office_container, word_session_safe
from .word_windows import WordWindowsConverter

_WORD_CLSID: Final = r"SOFTWARE\Classes\Word.Application\CLSID"
_WORD_APP_PATH: Final = (
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Winword.exe"
)


def _windows_word(probe: Probe) -> WordWindowsConverter | None:
    # Windows normalizes os.environ keys to uppercase before the probe copies it.
    root = probe.env.get("SYSTEMROOT") or probe.env.get("SystemRoot")
    if not root or not (base := Path(root)).is_absolute():
        return None
    system = base / "System32"
    powershell = system / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    if not probe.is_file(powershell) or not probe.registry("HKLM", _WORD_CLSID, ""):
        return None
    launcher = probe.registry("HKLM", _WORD_APP_PATH, "")
    if (
        not launcher
        or not (path := Path(launcher)).is_absolute()
        or not probe.is_file(path)
    ):
        return None
    return WordWindowsConverter(powershell, system / "taskkill.exe")


def native_converters(probe: Probe) -> list[OfficeConverter]:
    """Return the detected native converters in host preference order."""
    if probe.os is HostOs.WINDOWS:
        word = _windows_word(probe)
        return [word] if word is not None else []
    if probe.os is not HostOs.MACOS or not probe.is_file(OSASCRIPT):
        return []
    roots = (Path("/Applications"), probe.home / "Applications")
    converters: list[OfficeConverter] = []
    if word_session_safe() and any(
        probe.is_dir(root / "Microsoft Word.app") for root in roots
    ):
        converters.append(WordMacConverter(office_container(probe.home)))
    if any(
        probe.is_dir(root / "Pages.app")
        for root in (*roots, Path("/System/Applications"))
    ):
        converters.append(PagesConverter())
    return converters
