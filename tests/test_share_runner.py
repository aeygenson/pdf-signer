import os
import signal
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event, Timer
from time import monotonic, sleep
from typing import Final

import pytest

from pdf_signer.core.platform import HostOs
from pdf_signer.core.share import runner
from pdf_signer.core.share.process_windows import WindowsJob
from pdf_signer.core.share.runner import (
    LaunchStatus,
    RunResult,
    TreeOutcome,
    launch,
    run,
    run_tree,
)

_SLEEP = (
    "import os, sys, time; from pathlib import Path; "
    "Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(30)"
)

_CHILD_TREE: Final = """
import subprocess
import sys
import time
from pathlib import Path

step, survivor, mode = sys.argv[1:]
subprocess.Popen([
    sys.executable, "-c",
    "import sys, time; from pathlib import Path; "
    "Path(sys.argv[1]).touch(); time.sleep(3); Path(sys.argv[2]).touch()",
    step, survivor,
])
while not Path(step).is_file():
    time.sleep(0.01)
if mode != "exit":
    time.sleep(10)
"""


def test_runner_reports_exit_and_missing_program(tmp_path: Path) -> None:
    assert launch([sys.executable, "-c", ""]) == LaunchStatus.STARTED
    assert launch([sys.executable, "-c", "raise SystemExit(3)"]) == LaunchStatus.FAILED
    assert launch([str(tmp_path / "unknown")]) == LaunchStatus.NOT_FOUND
    assert run([str(tmp_path / "unknown")]) == RunResult(None, "")
    result = run([sys.executable, "-c", "print('x' * 70000)"])
    assert result == RunResult(0, "x" * 65536)


@pytest.mark.skipif(
    os.name == "nt", reason="Signal zero probes process liveness on POSIX"
)
def test_helper_timeout_kills_and_waits_for_child(tmp_path: Path) -> None:
    marker = tmp_path / "helper.pid"
    start = monotonic()
    assert run([sys.executable, "-c", _SLEEP, str(marker)], timeout=0.5) == RunResult(
        None, ""
    )
    assert monotonic() - start < 1.5
    pid = int(marker.read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


@pytest.mark.skipif(
    os.name == "nt", reason="Signal zero probes process liveness on POSIX"
)
def test_gui_launcher_returns_while_child_is_still_running(tmp_path: Path) -> None:
    marker = tmp_path / "launcher.pid"
    start = monotonic()
    status = launch([sys.executable, "-c", _SLEEP, str(marker)], grace=0.5)
    pid = int(marker.read_text())
    try:
        assert status == LaunchStatus.STARTED
        assert monotonic() - start < 1.5
        os.kill(pid, 0)
    finally:
        os.kill(pid, signal.SIGTERM)


@dataclass
class _FakeKernel:
    failure: str
    calls: list[tuple[str, ...]] = field(default_factory=list)

    def create(self) -> int | None:
        self.calls.append(("create",))
        return None if self.failure == "create" else 10

    def configure(self, job: int) -> bool:
        self.calls.append(("configure", str(job)))
        return self.failure != "configure"

    def assign(self, job: int, pid: int) -> bool:
        self.calls.append(("assign", str(job), str(pid)))
        return self.failure != "assign"

    def terminate(self, job: int) -> bool:
        self.calls.append(("terminate", str(job)))
        return self.failure != "terminate"

    def resume(self, pid: int) -> bool:
        self.calls.append(("resume", str(pid)))
        return self.failure != "resume"

    def close(self, handle: int) -> None:
        self.calls.append(("close", str(handle)))


@pytest.mark.parametrize(
    ("failure", "calls"),
    [
        ("create", ["create"]),
        ("configure", ["create", "configure", "close"]),
        ("assign", ["create", "configure", "assign", "close"]),
        ("terminate", ["create", "configure", "assign", "terminate", "close"]),
        ("", ["create", "configure", "assign", "terminate", "close"]),
    ],
)
def test_windows_job_closes_its_handle_once(failure: str, calls: list[str]) -> None:
    kernel = _FakeKernel(failure)
    job = WindowsJob(21, kernel)
    job.terminate()
    job.terminate()
    assert [call[0] for call in kernel.calls] == calls
    if "assign" in calls:
        assert ("assign", "10", "21") in kernel.calls


@pytest.mark.parametrize("failure", ["assign", ""])
def test_windows_runner_contains_fast_exit_before_resuming(
    monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    kernel = _FakeKernel(failure)
    killed: list[int] = []
    options: dict[str, object] = {}

    class FakeProcess:
        pid = 21

        def __init__(self, argv: list[str], **kwargs: object) -> None:
            assert argv == ["helper"]
            options.update(kwargs)
            self.suspended = bool(kwargs["creationflags"] == 0x08000204)

        def poll(self) -> int | None:
            return (
                None if self.suspended and ("resume", "21") not in kernel.calls else 0
            )

        def kill(self) -> None:
            killed.append(self.pid)

        def wait(self, timeout: float) -> int:
            assert timeout > 0
            assert killed == ([self.pid] if failure else [])
            return 1

    monkeypatch.setattr(runner, "current_os", lambda: HostOs.WINDOWS)
    monkeypatch.setattr(subprocess, "Popen", FakeProcess)
    monkeypatch.setattr(runner, "WindowsJob", lambda pid: WindowsJob(pid, kernel))
    expected = TreeOutcome.FAILED if failure else TreeOutcome.DONE
    assert run_tree(["helper"], timeout=5).outcome == expected
    assert options["start_new_session"] is False
    assert options["creationflags"] == 0x08000204
    assert options["shell"] is False
    assert kernel.calls[-1] == ("close", "10")
    expected_calls = ["create", "configure", "assign"]
    if not failure:
        expected_calls.extend(["resume", "terminate"])
    assert [call[0] for call in kernel.calls] == [*expected_calls, "close"]


def test_run_tree_caps_stdout_and_decodes_invalid_utf8() -> None:
    argv = [
        sys.executable,
        "-c",
        "import os; os.write(1, b'\\xff' + b'a' * 70000); os.write(2, b'private')",
    ]
    result = run_tree(argv, timeout=5, capture=True)
    assert result.outcome == TreeOutcome.DONE
    assert result.returncode == 0
    assert result.output == "\ufffd" + "a" * (64 * 1024 - 1)
    assert run_tree(argv, timeout=5).output == ""


def test_run_tree_timeout_and_prelaunch_cancel() -> None:
    argv = [sys.executable, "-c", "import time; time.sleep(30)"]
    assert run_tree(argv, timeout=0.1).outcome == TreeOutcome.TIMEOUT
    cancel = Event()
    cancel.set()
    assert run_tree(argv, timeout=5, cancel=cancel).outcome == TreeOutcome.CANCELLED


def test_launch_can_ignore_nonzero_exit_status() -> None:
    argv = [sys.executable, "-c", "raise SystemExit(1)"]
    assert launch(argv) == LaunchStatus.FAILED
    assert launch(argv, ignore_exit_code=True) == LaunchStatus.STARTED


@pytest.mark.parametrize(
    ("mode", "outcome"),
    [
        ("exit", TreeOutcome.DONE),
        ("cancel", TreeOutcome.CANCELLED),
        ("timeout", TreeOutcome.TIMEOUT),
    ],
)
def test_run_tree_kills_descendants_on_native_host(
    tmp_path: Path, mode: str, outcome: TreeOutcome
) -> None:
    started = tmp_path / "child-started"
    survivor = tmp_path / "child-survived"
    cancel = Event()
    timer = Timer(1.5, cancel.set)
    if mode == "cancel":
        timer.start()
    started_at = monotonic()
    try:
        result = run_tree(
            [sys.executable, "-c", _CHILD_TREE, str(started), str(survivor), mode],
            cancel=cancel,
            timeout=2.0,
        )
    finally:
        timer.cancel()
    assert result.outcome == outcome
    assert started.is_file()
    sleep(max(0.0, started_at + 5.0 - monotonic()))
    assert not survivor.exists()
