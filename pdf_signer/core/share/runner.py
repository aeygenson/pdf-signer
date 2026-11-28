"""Run desktop helpers and detach GUI launchers from the application."""

import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from tempfile import TemporaryFile
from threading import Thread
from typing import Final

_OUTPUT_LIMIT: Final = 64 * 1024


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
