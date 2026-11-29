"""Load, validate, and save application settings."""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .core.fsutil import atomic_write_bytes, ensure_private_dir, ensure_safe_parent
from .paths import config_dir

log = logging.getLogger(__name__)
THUMBNAIL_MIN = 100
THUMBNAIL_MAX = 400


@dataclass
class Settings:
    """Store user preferences and preserve settings from newer versions."""

    version: int = 1
    language: str | None = None
    theme: str = "system"
    dark_pages: bool = False
    recent_files: list[str] = field(default_factory=list)
    date_format: str = "iso"
    zoom_mode: str = "fit_width"
    thumbnail_size: int = 200
    thumbnail_width: int | None = None
    thumbnails_visible: bool = True
    form_highlight: bool = True
    window: dict[str, int] = field(default_factory=lambda: {"w": 1100, "h": 800})
    _extra: dict[str, object] = field(default_factory=dict, repr=False)
    toolbar_style: str = "icons"

    @classmethod
    def load(cls, path: Path | None = None) -> Settings:  # noqa: C901  # PY-DEF-2: Preserve settings validation and backup sequencing pending a security-reviewed rewrite.
        """Load existing settings and back up malformed input."""
        app_path = path is None
        path = path or config_dir() / "settings.json"
        settings = cls()
        checks: dict[str, Callable[[object], bool]] = {
            "version": lambda v: type(v) is int and v >= 1,
            "language": lambda v: v in (None, "ru", "en"),
            "theme": lambda v: v in ("system", "light", "dark"),
            "toolbar_style": lambda value: value in ("icons", "icons_text", "text"),
            "dark_pages": lambda v: type(v) is bool,
            "recent_files": lambda v: (
                isinstance(v, list)
                and all(
                    isinstance(p, str) and "\x00" not in p and Path(p).is_absolute()
                    for p in v
                )
            ),
            "date_format": lambda v: isinstance(v, str) and bool(v),
            "zoom_mode": lambda v: v in ("fit_width", "fit_page", "custom"),
            "thumbnail_size": lambda v: type(v) is int,
            "thumbnail_width": lambda v: (
                v is None or (type(v) is int and 0 < v <= 16777215)
            ),
            "thumbnails_visible": lambda v: type(v) is bool,
            "form_highlight": lambda v: type(v) is bool,
        }
        broken = False
        try:
            if app_path:
                ensure_private_dir(path.parent, create=False)
            else:
                ensure_safe_parent(path, create=False)
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Expected an object")  # noqa: TRY004, TRY301  # PY-ERR-8: Malformed JSON shape goes through the existing backup handler.
            for key, value in data.items():
                if key == "window":
                    if not isinstance(value, dict):
                        broken = True
                        continue
                    for dimension, size in value.items():
                        if dimension not in ("w", "h") or (
                            type(size) is int and 0 < size <= 16777215
                        ):
                            settings.window[dimension] = size
                        else:
                            broken = True
                elif key not in checks:
                    settings._extra[key] = value
                elif checks[key](value):
                    setattr(settings, key, value)
                else:
                    broken = True
        except FileNotFoundError:
            return settings
        except ValueError, RecursionError:
            broken = True
        except OSError:
            log.warning("Could not read settings")
        if broken:
            log.warning("Invalid settings; keeping a backup")
            try:
                path.replace(path.with_name(path.name + ".bad"))
            except OSError:
                log.warning("Could not back up settings")
        settings.recent_files = list(dict.fromkeys(settings.recent_files))[:10]
        settings.thumbnail_size = max(
            THUMBNAIL_MIN, min(THUMBNAIL_MAX, settings.thumbnail_size)
        )
        return settings

    def add_recent(self, path: Path) -> None:
        """Add a file to the front of the bounded recent files list."""
        self.recent_files = list(
            dict.fromkeys([str(path.absolute()), *self.recent_files])
        )[:10]

    def save(self, path: Path | None = None) -> None:
        """Atomically write settings to the supplied or default path."""
        if path is None:
            path = config_dir() / "settings.json"
            ensure_private_dir(path.parent)
        else:
            ensure_safe_parent(path, create=True)
        self.recent_files = list(
            dict.fromkeys(name for name in self.recent_files if Path(name).is_file())
        )[:10]
        fields = {key: value for key, value in vars(self).items() if key != "_extra"}
        payload = json.dumps(self._extra | fields, ensure_ascii=False, indent=2) + "\n"
        atomic_write_bytes(path, payload.encode(), mode=0o600)
