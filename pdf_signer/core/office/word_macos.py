"""Export guarded Word documents in the macOS Office group container."""

import logging
import re
import shutil
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
from typing import ClassVar

from pdf_signer.core.convert_types import (
    ConvertCancelled,
    ConvertError,
    ConverterUnavailable,
)
from pdf_signer.core.share.runner import run

from .mac_cleanup import MacOfficeApp, run_cleanup, script_argv
from .script_run import last_line, raise_for, run_helper
from .stale import OFFICE_PREFIX
from .word_guard import WORD_SUFFIXES, word_link_risk
from .word_macos_script import CONVERT_SCRIPT, PROBE_SCRIPT

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

log = logging.getLogger(__name__)
_unsafe = (
    Event()
)  # PY-DEF-7: Approved session-wide circuit breaker after a failed restore.


@contextmanager
def _automation_lock(container: Path) -> Iterator[None]:
    # Keep the lock file in place so every process locks the same inode.
    try:
        stream = (container / ".pdf-signer-word.lock").open("a+b")
    except OSError as error:
        raise ConverterUnavailable from error
    with stream:
        try:
            if sys.platform == "win32":
                # Windows can exercise the converter with a fake AppleScript runner.
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ConverterUnavailable from error
        yield


def office_container(home: Path) -> Path:
    """Return Word's group container location."""
    return home / "Library" / "Group Containers" / "UBF8T346G9.Office"


def word_session_safe() -> bool:
    """Report whether a previous conversion failed to restore Word."""
    return not _unsafe.is_set()


def _probe() -> tuple[str, int]:
    result = run(script_argv(PROBE_SCRIPT), timeout=5)
    if result.returncode == 0:
        marker = last_line(result.stdout)
        if marker == "PDFSIGNER:state:stopped:0":
            return "stopped", 0
        if match := re.fullmatch(r"PDFSIGNER:state:running:([123])", marker):
            return "running", int(match[1])
    raise ConverterUnavailable


@contextmanager
def _container_workspace(container: Path) -> Iterator[Path]:
    try:
        directory = TemporaryDirectory(prefix=OFFICE_PREFIX, dir=container)
    except OSError as error:
        raise ConverterUnavailable from error
    with directory as name:
        yield Path(name)


@dataclass(frozen=True, slots=True)
class WordMacConverter:
    """Use a guarded, shared Word instance and restore its security setting."""

    container: Path
    name: ClassVar[str] = "word"
    suffixes: ClassVar[frozenset[str]] = WORD_SUFFIXES

    def convert(
        self, src: Path, outdir: Path, cancel: Event | None, *, timeout: float
    ) -> None:
        """Export a private copy from Word's sandbox-accessible container."""
        deadline = monotonic() + timeout
        with _automation_lock(self.container):
            if not word_session_safe() or word_link_risk(src):
                raise ConverterUnavailable
            with _container_workspace(self.container) as directory:
                copied = directory / src.name
                shutil.copyfile(src, copied)
                output = directory / src.with_suffix(".pdf").name
                self._export(copied, output, cancel, deadline)
                shutil.move(output, outdir / output.name)

    def _export(
        self, copied: Path, output: Path, cancel: Event | None, deadline: float
    ) -> None:
        state, value = _probe()
        if cancel is not None and cancel.is_set():
            raise ConvertCancelled
        if (remaining := deadline - monotonic()) <= 0:
            raise ConvertError("convert.timeout")
        try:
            argv = script_argv(CONVERT_SCRIPT, str(copied), str(output))
            result = run_helper(argv, None, cancel, remaining)
            log.debug("Office helper %s: %s", self.name, result.status)
            raise_for(result)
        finally:
            if not run_cleanup(MacOfficeApp.WORD, state, value, str(copied)):
                _unsafe.set()
                log.warning(
                    "Word cleanup could not be confirmed. Word disabled for this session."
                )
