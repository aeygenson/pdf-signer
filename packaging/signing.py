"""Gate the future distribution signing step."""

import argparse
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Final

REQUIRED: Final = {
    "windows": ("WINDOWS_CERT_PFX_BASE64", "WINDOWS_CERT_PASSWORD"),
    "macos": ("MACOS_SIGN_IDENTITY", "MACOS_CERT_P12_BASE64", "MACOS_CERT_PASSWORD"),
}


def signing_requested(env: Mapping[str, str], target: str) -> bool:
    """Require all credentials for the selected platform."""
    return all(env.get(name, "").strip() for name in REQUIRED[target])


def sign(target: str, path: Path) -> None:
    """Fail closed until distribution signing is implemented."""
    raise RuntimeError(
        f"{target}: signing is not implemented yet for {path.name}; "
        "add keychain import and signtool here"
    )


def main() -> None:
    """Validate the signing request before invoking the signing hook."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=REQUIRED)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    if not signing_requested(os.environ, args.target):
        sys.stdout.write("signing skipped: no certificate configured\n")
        return
    sign(args.target, args.path)


if __name__ == "__main__":
    main()
