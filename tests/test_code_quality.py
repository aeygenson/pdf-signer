import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_collected_node_ids_fit_in_ci_log_lines() -> None:
    result = subprocess.run(  # noqa: S603  # PY-SEC-2: Collect the local suite with fixed arguments.
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "tests"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, (result.stdout + result.stderr)[-2000:]
    oversized = [
        (line[:100], len(line))
        for line in result.stdout.splitlines()
        if line.startswith(("tests/", "tests\\")) and "::" in line and len(line) > 200
    ]
    assert not oversized, oversized


@pytest.mark.parametrize(
    ("module", "args"),
    [
        pytest.param("ruff", ("check",), id="ruff-check"),
        pytest.param("ruff", ("format", "--check"), id="ruff-format"),
        pytest.param("mypy", ("--platform", "linux"), id="mypy-linux"),
        pytest.param("mypy", ("--platform", "win32"), id="mypy-windows"),
        pytest.param("mypy", ("--platform", "darwin"), id="mypy-macos"),
    ],
)
def test_code_quality(module: str, args: tuple[str, ...]) -> None:
    if importlib.util.find_spec(module) is None:
        pytest.skip(
            f"{module} is missing. Install the dev extra with pip install -e '.[dev]'."
        )
    result = subprocess.run(  # noqa: S603  # PY-SEC-2: Tool and arguments are fixed above.
        [sys.executable, "-m", module, *args, "pdf_signer", "tests", "packaging"],
        cwd=ROOT,
        env={**os.environ, "MYPYPATH": str(ROOT / "packaging")},
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
