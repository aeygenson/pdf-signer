import tomllib
from pathlib import Path


def test_pyobjc_dependencies_are_pinned_and_darwin_only() -> None:
    project = Path(__file__).resolve().parents[1] / "pyproject.toml"
    with project.open("rb") as stream:
        dependencies = tomllib.load(stream)["project"]["dependencies"]
    assert [item for item in dependencies if item.lower().startswith("pyobjc")] == [
        "pyobjc-core==13.1; sys_platform == 'darwin'",
        "pyobjc-framework-Cocoa==13.1; sys_platform == 'darwin'",
    ]
