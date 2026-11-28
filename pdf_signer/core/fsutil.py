import logging
import os
import stat
from collections.abc import Callable
from pathlib import Path
from tempfile import NamedTemporaryFile

log = logging.getLogger(__name__)


def atomic_write_bytes(target: Path, data: bytes, *, mode: int | None = None,
                       verify: Callable[[Path], None] | None = None) -> None:
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(dir=target.parent, prefix=f".{target.name}.",
                                suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            if verify is not None:
                verify(temporary)
            # Keep the staging file private until the verified output is ready.
            if hasattr(os, "fchmod"):
                final_mode = mode
                if final_mode is None and target.exists():
                    final_mode = stat.S_IMODE(target.stat().st_mode)
                if final_mode is not None:
                    os.fchmod(stream.fileno(), final_mode)
                    os.fsync(stream.fileno())
        fd = (os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
              if hasattr(os, "O_DIRECTORY") else None)
        try:
            os.replace(temporary, target)
            if fd is not None:
                try:
                    os.fsync(fd)
                except OSError:
                    # The replacement already committed. Do not report an unchanged target.
                    log.warning("Could not synchronize the directory after atomic replacement")
        finally:
            if fd is not None:
                os.close(fd)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
