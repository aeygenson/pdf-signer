import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from typing import Final

import pytest

from pdf_signer.core.convert import ConvertCancelled, ConvertError, convert_to_pdf
from pdf_signer.core.converter_find import Converter
from pdf_signer.core.share.runner import TreeOutcome, TreeResult, run_tree

_PROCESS: Final = """import os
import subprocess
import sys
import time
from pathlib import Path

marker, mode = sys.argv[1:3]
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
target = Path(marker)
stage = target.with_suffix(".new")
stage.write_text(f"{os.getpid()} {child.pid}")
stage.replace(target)
if mode != "exit":
    time.sleep(30)
"""

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux process groups")


def _wait_for_marker(marker: Path) -> list[int]:
    deadline = monotonic() + 3
    while not marker.is_file() and monotonic() < deadline:
        sleep(0.01)
    return [int(pid) for pid in marker.read_text().split()]


def _running(pid: int) -> bool:
    try:
        status = Path(f"/proc/{pid}/stat").read_text()
    except FileNotFoundError, ProcessLookupError:
        return False
    # A container's init can retain a killed and already inactive orphan as a zombie.
    return not status.rsplit(")", 1)[-1].startswith((" Z ", " X "))


def _assert_dead(pids: list[int]) -> None:
    deadline = monotonic() + 2
    while any(map(_running, pids)) and monotonic() < deadline:
        sleep(0.01)
    assert len(pids) == 2
    assert not any(map(_running, pids))
    with pytest.raises(ProcessLookupError):
        os.kill(pids[0], 0)


def test_process_exits_while_reading_proc_stat(monkeypatch: pytest.MonkeyPatch) -> None:
    def disappeared(_path: Path) -> str:
        raise ProcessLookupError

    monkeypatch.setattr(Path, "read_text", disappeared)
    assert not _running(123)


@pytest.mark.parametrize("mode", ["cancel", "timeout", "exit"])
def test_conversion_kills_children_and_removes_workspace(
    mode: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspaces = tmp_path / "workspaces"
    workspaces.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(workspaces))
    source = tmp_path / "source.rtf"
    original = rb"{\rtf1 test}"
    source.write_bytes(original)
    marker = tmp_path / "pids"
    converter = Converter(sys.executable, ("-c", _PROCESS, str(marker), mode))
    cancel = Event()
    timeout = 1.5 if mode == "timeout" else 10.0
    with ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(
            convert_to_pdf, source, converter=converter, cancel=cancel, timeout=timeout
        )
        try:
            pids = _wait_for_marker(marker)
            if mode == "cancel":
                cancel.set()
                with pytest.raises(ConvertCancelled):
                    job.result(timeout=3)
            else:
                key = "timeout" if mode == "timeout" else "failed"
                with pytest.raises(ConvertError, match=rf"^convert\.{key}$"):
                    job.result(timeout=3)
        finally:
            cancel.set()
    _assert_dead(pids)
    assert not list(workspaces.iterdir())
    assert source.read_bytes() == original
    assert not list(tmp_path.glob(".~lock.*"))


def test_run_tree_reports_all_outcomes(tmp_path: Path) -> None:
    assert run_tree([sys.executable, "-c", "raise SystemExit(7)"], timeout=3) == (
        TreeResult(TreeOutcome.DONE, 7)
    )
    assert run_tree([str(tmp_path / "nonexistent")], timeout=3) == (
        TreeResult(TreeOutcome.FAILED, None)
    )
    assert run_tree(
        [sys.executable, "-c", "import time; time.sleep(30)"], timeout=0.05
    ) == TreeResult(TreeOutcome.TIMEOUT, None)
    cancel = Event()
    cancel.set()
    assert run_tree([str(tmp_path / "nonexistent")], timeout=3, cancel=cancel) == (
        TreeResult(TreeOutcome.CANCELLED, None)
    )
