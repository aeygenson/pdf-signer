import tomllib

import pytest
from packaging_modules import PACKAGING, ROOT, load


@pytest.mark.parametrize("target", ["windows", "macos"])
def test_constraints_match_project_pins_and_are_used_by_ci(
    target: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    checker = load("check_pins.py", monkeypatch)
    filename = f"constraints-{target}.txt"
    constraints = (PACKAGING / filename).read_text(encoding="utf-8")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dependencies = project["project"]
    expected = [
        *project["build-system"]["requires"],
        *dependencies["optional-dependencies"]["build"],
        *(
            requirement.split(";", maxsplit=1)[0].strip()
            for requirement in dependencies["dependencies"]
            if target == "macos" or ";" not in requirement
        ),
    ]
    assert checker.diff_pins(constraints, "\n".join(expected))[0] == []
    workflow = (ROOT / ".github/workflows/package.yml").read_text(encoding="utf-8")
    assert f"constraints: packaging/{filename}" in workflow
    assert 'pip install -c "${{ matrix.constraints }}" -e ".[build]"' in workflow
    assert 'check_pins.py "${{ matrix.constraints }}"' in workflow


def test_diff_pins_reports_missing_extra_and_changed_versions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    checker = load("check_pins.py", monkeypatch)
    assert checker.diff_pins(
        "PySide6_Essentials==6.12.0", "pyside6-essentials==6.12.0"
    ) == (
        [],
        [],
    )
    assert checker.diff_pins(
        "extra==1\nchanged==1", "# Pins\n\nmissing==1\nchanged==2"
    ) == (
        ["changed==2", "missing==1"],
        ["changed==1", "extra==1"],
    )


@pytest.mark.parametrize(
    "invalid", ["package>=1", "package @ https://example.com", "p_q==1\nP-Q==2"]
)
def test_diff_pins_rejects_unpinned_or_duplicate_entries(
    invalid: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    checker = load("check_pins.py", monkeypatch)
    with pytest.raises(ValueError, match="pin"):
        checker.diff_pins(invalid, "")
