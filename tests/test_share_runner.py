import os
import signal
import sys
from pathlib import Path
from time import monotonic

import pytest

from pdf_signer.core.share.runner import LaunchStatus, RunResult, launch, run

_SLEEP = (
    "import os, sys, time; from pathlib import Path; "
    "Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(30)"
)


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
