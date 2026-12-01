import ast
import re
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[1]


def test_acceptance_map_references_existing_checks() -> None:
    doc = (ROOT / "docs/acceptance.md").read_text(encoding="utf-8")
    assert len(doc.splitlines()) <= 200
    assert re.findall(r"^\| (\d+)\. ", doc, re.MULTILINE) == [
        str(criterion) for criterion in range(1, 12)
    ]
    _, checklist = doc.split("## Live checklist\n")
    assert re.findall(r"^### (.+)$", checklist, re.MULTILINE) == [
        "Windows",
        "macOS",
        "Linux",
    ]
    for path, name in re.findall(r"(tests/[\w/]+\.py)(?:::(test_\w+))?", doc):
        source = ROOT / path
        assert source.is_file(), path
        if name:
            mod = ast.parse(source.read_text(encoding="utf-8"))
            assert any(
                isinstance(node, ast.FunctionDef) and node.name == name
                for node in mod.body
            ), (path, name)
