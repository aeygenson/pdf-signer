"""Export Word documents through an isolated Windows automation helper."""

import logging
import os
import re
from base64 import b64encode
from dataclasses import dataclass
from pathlib import Path
from threading import Event
from typing import ClassVar

from pdf_signer.core.convert_types import ConverterUnavailable
from pdf_signer.core.share.runner import run

from .script_run import HelperStatus, raise_for, run_helper
from .word_guard import WORD_SUFFIXES, word_link_risk
from .word_windows_script import SCRIPT

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class WordWindowsConverter:
    """Use the system PowerShell and a newly created Word COM instance."""

    powershell: Path
    taskkill: Path
    name: ClassVar[str] = "word"
    suffixes: ClassVar[frozenset[str]] = WORD_SUFFIXES

    def convert(
        self, src: Path, outdir: Path, cancel: Event | None, *, timeout: float
    ) -> None:
        """Export a guarded private copy to PDF."""
        if word_link_risk(src):
            raise ConverterUnavailable
        pid_file = outdir.parent / "word.pid"
        env = {
            **os.environ,
            "PDFSIGNER_SRC": str(src),
            "PDFSIGNER_OUT": str(outdir / src.with_suffix(".pdf").name),
            "PDFSIGNER_PID": str(pid_file),
        }
        argv = [
            str(self.powershell),
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-EncodedCommand",
            b64encode(SCRIPT.encode("utf-16le")).decode("ascii"),
        ]
        result = run_helper(argv, env, cancel, timeout)
        log.debug("Office helper %s: %s", self.name, result.status)
        if result.status in {
            HelperStatus.CANCELLED,
            HelperStatus.TIMEOUT,
            HelperStatus.FAILED,
        }:
            self._kill_word(pid_file)
        raise_for(result)

    def _kill_word(self, pid_file: Path) -> None:
        try:
            with pid_file.open("rb") as stream:
                pid = stream.read(11)
        except OSError:
            return  # The helper may have stopped before identifying its Word instance.
        if re.fullmatch(rb"[0-9]{1,10}", pid) and int(pid):
            run(
                [str(self.taskkill), "/PID", pid.decode("ascii"), "/T", "/F"], timeout=5
            )
