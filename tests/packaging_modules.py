"""Load the standalone packaging scripts without shadowing PyPI packaging."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGING = ROOT / "packaging"


def load(relative: str, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    path = PACKAGING / relative
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    with monkeypatch.context() as context:
        context.syspath_prepend(str(PACKAGING))
        spec.loader.exec_module(module)
    return module
