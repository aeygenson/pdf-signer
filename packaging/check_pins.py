"""Check that the build environment matches the platform constraints exactly."""

import argparse
import re
import subprocess
import sys
from pathlib import Path


def _parse_pins(contents: str) -> set[str]:
    versions: dict[str, str] = {}
    for line in contents.splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        match = re.fullmatch(r"([\w.-]+)==([A-Za-z0-9][A-Za-z0-9.+!_-]*)", entry)
        if match is None:
            raise ValueError("Expected an exact package pin on each non-comment line")
        name, version = match.groups()
        name = re.sub(r"[-_.]+", "-", name).lower()
        if name in versions:
            raise ValueError(f"Duplicate pin for {name}")
        versions[name] = version
    return {f"{name}=={version}" for name, version in versions.items()}


def diff_pins(frozen: str, wanted: str) -> tuple[list[str], list[str]]:
    """Return missing and unexpected pins in sorted order."""
    installed = _parse_pins(frozen)
    expected = _parse_pins(wanted)
    return sorted(expected - installed), sorted(installed - expected)


def main() -> None:
    """Fail if pip reports a package or version outside the expected set."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("constraints", type=Path)
    args = parser.parse_args()
    frozen = subprocess.run(  # noqa: S603  # PY-SEC-2: Run pip via the current interpreter.
        [sys.executable, "-m", "pip", "freeze", "--exclude-editable"],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    ).stdout
    try:
        missing, extra = diff_pins(frozen, args.constraints.read_text(encoding="utf-8"))
    except ValueError as error:
        parser.error(str(error))
    if missing or extra:
        raise SystemExit(
            f"Build environment differs from {args.constraints}: "
            f"missing {missing}, unexpected {extra}"
        )


if __name__ == "__main__":
    main()
