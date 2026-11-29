"""Resolve application directories and signature library paths."""

import os
from pathlib import Path

from pdf_signer.core.platform import HostOs, current_os


def _base_directory(variable: str, fallback: Path) -> Path:
    host = current_os()
    if host == HostOs.WINDOWS:
        variable, fallback = "APPDATA", Path("AppData") / "Roaming"
    elif host == HostOs.MACOS:
        return Path.home() / "Library" / "Application Support"
    base = Path(os.environ.get(variable, ""))
    return base if base.is_absolute() else Path.home() / fallback


def config_dir() -> Path:
    """Return the application configuration directory."""
    return _base_directory("XDG_CONFIG_HOME", Path(".config")) / "pdf-signer"


def data_dir() -> Path:
    """Return the application data directory."""
    return _base_directory("XDG_DATA_HOME", Path(".local") / "share") / "pdf-signer"


def library_dir() -> Path:
    """Return the default library root."""
    return data_dir()


def library_index(root: Path) -> Path:
    """Return the index path under the given library root."""
    return root / "library.json"


def signature_dir(root: Path) -> Path:
    """Return the image directory under the given library root."""
    return root / "signatures"


def linux_office_locations(home: Path) -> tuple[Path, tuple[Path, Path]]:
    """Return the Linux Snap launcher and Flatpak installation roots."""
    return Path("/snap/bin/libreoffice"), (
        Path("/var/lib/flatpak"),
        home / ".local/share/flatpak",
    )
