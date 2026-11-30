import subprocess
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from typing import Final

from pdf_signer.core.share.runner import TreeOutcome, run_tree

_CHILD: Final = """
import subprocess
import sys
import time
from pathlib import Path

child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
marker = Path(sys.argv[1])
pending = marker.with_suffix(".pending")
pending.write_text(str(child.pid), encoding="ascii")
pending.replace(marker)
time.sleep(30)
"""


def process_query(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603  # PY-SEC-2: Fixed OS tools and test process IDs.
        argv,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=10,
        check=False,
    )


def check_tree_cancellation(tmp_path: Path, running: Callable[[int], bool]) -> None:
    marker = tmp_path / "grandchild.pid"
    cancel = Event()
    argv = [sys.executable, "-c", _CHILD, str(marker)]
    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(run_tree, argv, timeout=20, cancel=cancel)
        try:
            deadline = monotonic() + 10
            while not marker.is_file() and not result.done() and monotonic() < deadline:
                sleep(0.05)
            assert marker.is_file()
            pid = int(marker.read_text(encoding="ascii"))
            assert running(pid)
        finally:
            cancel.set()
        assert result.result(timeout=10).outcome is TreeOutcome.CANCELLED
    deadline = monotonic() + 5
    while running(pid):
        assert monotonic() < deadline, f"Grandchild {pid} survived cancellation"
        sleep(0.05)
