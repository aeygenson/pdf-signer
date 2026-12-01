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


def library_db(root: Path) -> Path:
    """Return the SQLite library path."""
    return root / "library.sqlite3"


def library_publish_lock(root: Path) -> Path:
    """Return the exclusive database publication marker."""
    return library_db(root).with_suffix(".sqlite3.publish.lock")


def library_sidecars(root: Path) -> tuple[Path, ...]:
    """Return SQLite's possible companion paths for the library."""
    path = library_db(root)
    return tuple(
        path.with_name(path.name + suffix) for suffix in ("-journal", "-wal", "-shm")
    )


def legacy_backup_dir(root: Path) -> Path:
    """Return the directory reserved for migrated legacy files."""
    return root / "legacy-library"


def library_staging_prefix(root: Path) -> str:
    """Return the filename prefix reserved for staged library databases."""
    return f"{library_db(root).name}.migrating-"


def legacy_index_backup(root: Path) -> Path:
    """Return the old application's invalid index backup path."""
    return library_index(root).with_suffix(".json.bad")


def legacy_image(root: Path, item_id: str) -> Path:
    """Return the legacy image path for a validated item ID."""
    return signature_dir(root) / f"{item_id}.png"


def linux_office_locations(home: Path) -> tuple[Path, tuple[Path, Path]]:
    """Return the Linux Snap launcher and Flatpak installation roots."""
    return Path("/snap/bin/libreoffice"), (
        Path("/var/lib/flatpak"),
        home / ".local/share/flatpak",
    )
