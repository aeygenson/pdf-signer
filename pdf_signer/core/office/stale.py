"""Remove abandoned private office workspaces."""

import logging
import os
import shutil
import stat
from pathlib import Path
from time import time
from typing import Final

CONVERT_PREFIX: Final = "pdf-signer-convert-"
OFFICE_PREFIX: Final = "pdf-signer-"
log = logging.getLogger(__name__)


def remove_stale(
    base: Path, prefix: str, max_age: float = 3600, now: float | None = None
) -> None:
    """Remove old, owned directories directly under the workspace root."""
    cutoff = (time() if now is None else now) - max_age
    uid = os.getuid() if hasattr(os, "getuid") else None
    removed = failures = 0
    try:
        for child in base.iterdir():
            if not child.name.startswith(prefix):
                continue
            try:
                info = child.lstat()
                if (
                    stat.S_ISDIR(info.st_mode)
                    and not child.is_junction()
                    and (uid is None or uid == info.st_uid)
                    and info.st_mtime < cutoff
                ):
                    shutil.rmtree(child)
                    removed += 1
            except OSError:
                failures += 1
    except OSError:
        failures += 1
    if removed or failures:
        log.debug("Stale office workspaces removed=%d failures=%d", removed, failures)
