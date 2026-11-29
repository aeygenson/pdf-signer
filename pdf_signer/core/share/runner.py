"""Run desktop helpers and detach GUI launchers from the application."""

import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from tempfile import TemporaryFile
from threading import Event, Thread
from time import monotonic
from typing import Final

from .process_group import TreeOutcome as TreeOutcome
from .process_group import TreeResult as TreeResult
from .process_group import kill_and_reap

_OUTPUT_LIMIT: Final = 64 * 1024


def run_tree(
    argv: Sequence[str],
    *,
    timeout: float,
    cancel: Event | None = None,
    env: Mapping[str, str] | None = None,
) -> TreeResult:
    """Run a helper in its own POSIX session and kill remaining group members."""
    cancelled = cancel if cancel is not None else Event()
    if cancelled.is_set():
        return TreeResult(TreeOutcome.CANCELLED, None)
    if sys.platform == "win32":
        return TreeResult(TreeOutcome.FAILED, None)
    try:
        process = subprocess.Popen(  # noqa: S603  # PY-SEC-2: Caller supplies argv without a shell.
            list(argv),
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=True,
            env=env,
        )
    except OSError, ValueError:
        return TreeResult(TreeOutcome.FAILED, None)
    deadline = monotonic() + timeout
    try:
        while not cancelled.is_set():
            if (code := process.poll()) is not None:
                return TreeResult(TreeOutcome.DONE, code)
            if (remaining := deadline - monotonic()) <= 0:
                return TreeResult(TreeOutcome.TIMEOUT, None)
            cancelled.wait(min(remaining, 0.05))
        return TreeResult(TreeOutcome.CANCELLED, None)
    finally:
        kill_and_reap(process)


class LaunchStatus(StrEnum):
    """Describe the outcome of starting a desktop program."""

    STARTED = "started"
    FAILED = "failed"
    NOT_FOUND = "not_found"


@dataclass(frozen=True, slots=True)
class RunResult:
    """Capture helper output, with a null code for timeout or launch failure."""

    returncode: int | None
    stdout: str


def run(argv: Sequence[str], *, timeout: float = 2.0) -> RunResult:
    """Run a bounded helper without waiting for descendants to close pipes."""
    try:
        with TemporaryFile() as output:
            with subprocess.Popen(  # noqa: S603  # PY-SEC-2: Backend supplies an argument list without a shell.
                list(argv),
                shell=False,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.DEVNULL,
            ) as process:
                try:
                    code = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    process.kill()
                    return RunResult(None, "")
            output.seek(0)
            data = output.read(_OUTPUT_LIMIT)
    except OSError, ValueError:
        return RunResult(None, "")
    return RunResult(code, data.decode("utf-8", errors="replace"))


def launch(
    argv: Sequence[str], *, grace: float = 2.0, env: Mapping[str, str] | None = None
) -> LaunchStatus:
    """Detect immediate failure and leave long-running GUI processes alive."""
    try:
        process = subprocess.Popen(  # noqa: S603  # PY-SEC-2: Backend supplies an argument list without a shell.
            list(argv),
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=True,
            env=env,
        )
    except FileNotFoundError:
        return LaunchStatus.NOT_FOUND
    except OSError, ValueError:
        return LaunchStatus.FAILED
    try:
        code = process.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        Thread(target=process.wait, daemon=True).start()
        return LaunchStatus.STARTED
    return LaunchStatus.FAILED if code else LaunchStatus.STARTED
