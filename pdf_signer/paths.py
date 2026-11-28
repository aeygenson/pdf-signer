import os
from pathlib import Path


def _directory(variable: str, fallback: str) -> Path:
    base = Path(os.environ.get(variable, ""))
    return (base if base.is_absolute() else Path.home() / fallback) / "pdf-signer"


def config_dir() -> Path:
    return _directory("XDG_CONFIG_HOME", ".config")


def data_dir() -> Path:
    return _directory("XDG_DATA_HOME", ".local/share")


def library_dir() -> Path:
    return data_dir()


def library_index(root: Path) -> Path:
    return root / "library.json"


def signature_dir(root: Path) -> Path:
    return root / "signatures"
