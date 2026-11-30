"""Run desktop helpers and detach GUI launchers from the application."""

import subprocess
from collections.abc import Mapping, Sequence
from contextlib import nullcontext
from dataclasses import dataclass, replace
from enum import StrEnum
from tempfile import TemporaryFile
from threading import Event, Thread
from time import monotonic
from typing import Final

from pdf_signer.core.platform import HostOs, current_os

from .process_group import TreeOutcome as TreeOutcome
from .process_group import TreeResult as TreeResult
from .process_group import kill_and_reap
from .process_windows import (
    CREATE_NEW_PROCESS_GROUP,
    CREATE_NO_WINDOW,
    CREATE_SUSPENDED,
    DETACHED_PROCESS,
    WindowsJob,
)

_OUTPUT_LIMIT: Final = 64 * 1024
# Access denied, invalid image signature, and access disabled by policy.
_WINDOWS_START_DENIED: Final = frozenset({5, 577, 1260})


def run_tree(
    argv: Sequence[str],
    *,
    timeout: float,
    cancel: Event | None = None,
    env: Mapping[str, str] | None = None,
    capture: bool = False,
) -> TreeResult:
    """Run a bounded helper and kill its remaining descendants.

    On Windows the helper starts suspended and runs only after joining a job.
    """
    cancelled = cancel if cancel is not None else Event()
    if cancelled.is_set():
        return TreeResult(TreeOutcome.CANCELLED, None)
    try:
        with TemporaryFile() if capture else nullcontext() as output:
            descriptor = output.fileno() if output is not None else subprocess.DEVNULL
            result = _run_tree(argv, timeout, cancelled, env, descriptor)
            if output is not None:
                output.seek(0)
                result = replace(
                    result,
                    output=output.read(_OUTPUT_LIMIT).decode("utf-8", errors="replace"),
                )
            return result
    except OSError, ValueError, subprocess.TimeoutExpired:
        return TreeResult(TreeOutcome.FAILED, None)


def _start_tree_process(
    argv: Sequence[str],
    env: Mapping[str, str] | None,
    stdout: int,
    *,
    windows: bool,
) -> subprocess.Popen[bytes] | None:
    try:
        return subprocess.Popen(  # noqa: S603  # PY-SEC-2: Caller supplies argv without a shell.
            list(argv),
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=not windows,
            creationflags=(
                CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW | CREATE_SUSPENDED
                if windows
                else 0
            ),
            env=env,
        )
    except OSError as error:
        if windows and getattr(error, "winerror", None) in _WINDOWS_START_DENIED:
            return None
        raise


def _run_tree(
    argv: Sequence[str],
    timeout: float,
    cancelled: Event,
    env: Mapping[str, str] | None,
    stdout: int,
) -> TreeResult:
    windows = current_os() is HostOs.WINDOWS
    deadline = monotonic() + timeout
    process = _start_tree_process(argv, env, stdout, windows=windows)
    if process is None:
        if cancelled.is_set():
            return TreeResult(TreeOutcome.CANCELLED, None)
        if monotonic() >= deadline:
            return TreeResult(TreeOutcome.TIMEOUT, None)
        return TreeResult(TreeOutcome.START_DENIED, None)
    job = None
    try:
        if windows:
            job = WindowsJob(process.pid)
            if cancelled.is_set():
                return TreeResult(TreeOutcome.CANCELLED, None)
            if monotonic() >= deadline:
                return TreeResult(TreeOutcome.TIMEOUT, None)
            if not job.resume():
                return TreeResult(TreeOutcome.FAILED, None)
        while not cancelled.is_set():
            if (code := process.poll()) is not None:
                return TreeResult(TreeOutcome.DONE, code)
            if (remaining := deadline - monotonic()) <= 0:
                return TreeResult(TreeOutcome.TIMEOUT, None)
            cancelled.wait(min(remaining, 0.05))
        return TreeResult(TreeOutcome.CANCELLED, None)
    finally:
        if windows:
            _kill_windows(process, job)
        else:
            kill_and_reap(process)


def _kill_windows(process: subprocess.Popen[bytes], job: WindowsJob | None) -> None:
    try:
        if job is not None:
            job.terminate()
        if process.poll() is None:
            process.kill()
    finally:
        process.wait(timeout=5)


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
                creationflags=CREATE_NO_WINDOW if current_os() is HostOs.WINDOWS else 0,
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
    argv: Sequence[str],
    *,
    grace: float = 2.0,
    env: Mapping[str, str] | None = None,
    ignore_exit_code: bool = False,
) -> LaunchStatus:
    """Detect immediate failure and leave long-running GUI processes alive."""
    windows = current_os() is HostOs.WINDOWS
    try:
        process = subprocess.Popen(  # noqa: S603  # PY-SEC-2: Backend supplies an argument list without a shell.
            list(argv),
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=not windows,
            creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP if windows else 0,
            env=env,
        )
    except FileNotFoundError:
        return LaunchStatus.NOT_FOUND
    except OSError, ValueError:
        return LaunchStatus.FAILED
    if ignore_exit_code:
        Thread(target=process.wait, daemon=True).start()
        return LaunchStatus.STARTED
    try:
        code = process.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        Thread(target=process.wait, daemon=True).start()
        return LaunchStatus.STARTED
    return LaunchStatus.FAILED if code else LaunchStatus.STARTED
