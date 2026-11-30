import os
import subprocess
import sys

import pytest
from packaging_modules import PACKAGING, ROOT, load

MAPI_MODULE = "pdf_signer.core.share.windows_mapi"


def test_launcher_accepts_only_the_exact_mapi_prefix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    launcher = load("launcher.py", monkeypatch)
    assert launcher.mapi_helper_args(["app", "-I", "-m", MAPI_MODULE]) == []
    assert launcher.mapi_helper_args(
        ["app", "-I", "-m", MAPI_MODULE, "letter draft.pdf"]
    ) == ["letter draft.pdf"]
    for arguments in (
        [],
        ["sample.pdf"],
        ["-m", MAPI_MODULE],
        ["-I", "-m"],
        ["-I", "-m", "other.module"],
        ["-I", "-m", f"{MAPI_MODULE}.other"],
    ):
        assert launcher.mapi_helper_args(["app", *arguments]) is None


def test_launcher_propagates_mapi_usage_exit() -> None:
    result = subprocess.run(  # noqa: S603  # PY-SEC-2: Fixed helper command.
        [sys.executable, str(PACKAGING / "launcher.py"), "-I", "-m", MAPI_MODULE],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == 2, result.stderr
