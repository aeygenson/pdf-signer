"""Record a saved file version for validation before sharing."""

from dataclasses import dataclass
from pathlib import Path
from stat import S_ISREG


@dataclass(frozen=True, slots=True)
class SavedFile:
    """Describe the resolved path and filesystem identity of a saved file."""

    path: Path
    device: int
    inode: int
    size: int
    modified: int
    changed: int

    @classmethod
    def read(cls, path: Path) -> SavedFile | None:
        """Return the current regular-file version when it can be inspected."""
        try:
            resolved = path.resolve(strict=True)
            info = resolved.stat()
        except OSError, ValueError:
            return None
        if not S_ISREG(info.st_mode):
            return None
        return cls(
            resolved,
            info.st_dev,
            info.st_ino,
            info.st_size,
            info.st_mtime_ns,
            info.st_ctime_ns,
        )
