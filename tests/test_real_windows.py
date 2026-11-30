import csv
import os
import subprocess
import sys
from pathlib import Path

import pytest
from platform_marks import windows_only
from real_process_tree import check_tree_cancellation, process_query

from pdf_signer.core.fsutil import ensure_private_dir
from pdf_signer.core.share.runner import TreeOutcome, run_tree
from pdf_signer.paths import config_dir, data_dir
from pdf_signer.settings import Settings

pytestmark = windows_only


def test_windows_appdata_and_settings_round_trip() -> None:
    expected = Path(os.environ["APPDATA"]) / "pdf-signer"
    assert data_dir() == config_dir() == expected
    Settings(language="ru", theme="dark").save()
    assert (expected / "settings.json").is_file()
    assert Settings.load().theme == "dark"


def test_windows_rejects_junction_ancestor(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.mkdir()
    sentinel = target / "sentinel"
    sentinel.write_bytes(b"untouched")
    junction = tmp_path / "junction"
    cmd = Path(os.environ["SYSTEMROOT"]) / "System32" / "cmd.exe"
    # Work in the fixture directory so cmd only receives fixed ASCII names.
    subprocess.run(  # noqa: S603  # PY-SEC-2: Fixed mklink arguments and a separate working directory.
        [str(cmd), "/d", "/c", "mklink", "/J", "junction", "target"],
        cwd=tmp_path,
        timeout=10,
        check=True,
    )
    try:
        with pytest.raises(PermissionError):
            ensure_private_dir(junction / "storage")
        assert list(target.iterdir()) == [sentinel]
        assert sentinel.read_bytes() == b"untouched"
    finally:
        junction.rmdir()


def _running(pid: int) -> bool:
    tasklist = Path(os.environ["SYSTEMROOT"]) / "System32" / "tasklist.exe"
    result = process_query([str(tasklist), "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"])
    result.check_returncode()
    return any(
        len(row) > 1 and row[1] == str(pid)
        for row in csv.reader(result.stdout.splitlines())
    )


def test_windows_job_kills_grandchild(tmp_path: Path) -> None:
    check_tree_cancellation(tmp_path, _running)


def test_windows_runner_captures_output() -> None:
    result = run_tree(
        [sys.executable, "-c", "print('helper output')"], timeout=10, capture=True
    )
    assert result.outcome is TreeOutcome.DONE
    assert result.returncode == 0
    assert result.output.splitlines() == ["helper output"]
