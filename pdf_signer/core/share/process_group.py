"""Describe and clean up the isolated process group used by the runner."""

import os
import signal
import sys
from contextlib import suppress
from dataclasses import dataclass
from enum import StrEnum
from subprocess import Popen


class TreeOutcome(StrEnum):
    """Describe how a bounded process group finished."""

    DONE = "done"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    START_DENIED = "start_denied"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class TreeResult:
    """Record the group outcome and the leader's exit code if available."""

    outcome: TreeOutcome
    returncode: int | None
    output: str = ""


def kill_and_reap(process: Popen[bytes]) -> None:
    """Sweep a POSIX process group even after its wrapper has exited."""
    if sys.platform != "win32":
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    process.wait()
