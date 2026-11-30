"""Export office documents with Pages on macOS."""

import logging
from pathlib import Path
from threading import Event, Lock
from time import monotonic
from typing import Final

from pdf_signer.core.convert_types import (
    ConvertCancelled,
    ConvertError,
    ConverterUnavailable,
)
from pdf_signer.core.share.runner import run

from .mac_cleanup import MacOfficeApp, run_cleanup, script_argv
from .script_run import HelperStatus, last_line, raise_for, run_helper

log = logging.getLogger(__name__)
_lock = Lock()

PROBE_SCRIPT: Final = """if application "Pages" is running then return "running"
return "stopped" """

SCRIPT: Final = """on run argv
    set sourceFile to POSIX file (item 1 of argv)
    set outputFile to POSIX file (item 2 of argv)
    set wasRunning to application "Pages" is running
    set ownedDoc to missing value
    try
        tell application "Pages"
            set ownedDoc to open sourceFile
            export ownedDoc to outputFile as PDF
            close ownedDoc saving no
            if not wasRunning and (count of documents) is 0 then quit
        end tell
        return "PDFSIGNER:ok"
    on error number n
        if n is -1743 or n is -600 or n is -10810 then return "PDFSIGNER:unavailable"
        return "PDFSIGNER:failed"
    end try
end run"""


class PagesConverter:
    """Export from a private copy while leaving the user's documents alone."""

    name = "pages"
    suffixes = frozenset({".docx", ".doc", ".rtf"})

    def convert(
        self, src: Path, outdir: Path, cancel: Event | None, *, timeout: float
    ) -> None:
        """Open our copy, export it and close only the document we opened."""
        deadline = monotonic() + timeout
        if not _lock.acquire(blocking=False):
            raise ConverterUnavailable
        try:
            self._export(src, outdir, cancel, deadline)
        finally:
            _lock.release()

    def _export(
        self, src: Path, outdir: Path, cancel: Event | None, deadline: float
    ) -> None:
        probe = run(script_argv(PROBE_SCRIPT), timeout=5)
        state = last_line(probe.stdout)
        if probe.returncode != 0 or state not in {"running", "stopped"}:
            raise ConverterUnavailable
        if cancel is not None and cancel.is_set():
            raise ConvertCancelled
        if (remaining := deadline - monotonic()) <= 0:
            raise ConvertError("convert.timeout")
        argv = script_argv(SCRIPT, str(src), str(outdir / src.with_suffix(".pdf").name))
        result = run_helper(argv, None, cancel, remaining)
        log.debug("Office helper %s: %s", self.name, result.status)
        if result.status is not HelperStatus.OK and not run_cleanup(
            MacOfficeApp.PAGES, state, 0, str(src)
        ):
            log.warning("Pages cleanup could not be confirmed")
        raise_for(result)
