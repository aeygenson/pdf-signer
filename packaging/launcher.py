"""Run the application entry point from the frozen executable."""

import os
import runpy
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Final

MAPI_MODULE: Final = "pdf_signer.core.share.windows_mapi"


def mapi_helper_args(argv: Sequence[str]) -> list[str] | None:
    """Return the arguments for the allow-listed MAPI subprocess."""
    if list(argv[1:4]) == ["-I", "-m", MAPI_MODULE]:
        return list(argv[4:])
    return None


if __name__ == "__main__":
    if (args := mapi_helper_args(sys.argv)) is not None:
        sys.argv = ["windows_mapi", *args]
        runpy.run_module(MAPI_MODULE, run_name="__main__", alter_sys=True)
        raise SystemExit(0)

    if len(sys.argv) == 2 and (output := os.environ.get("PDF_SIGNER_EXPORT_SMOKE")):
        from export_smoke import run as run_export_smoke

        raise SystemExit(run_export_smoke(Path(sys.argv[1]), Path(output)))

    from pdf_signer.app import main

    raise SystemExit(main())
