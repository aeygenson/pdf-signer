"""Build the Windows x64 executable and per-user installer."""

import os
import platform
import shutil
import sys
from pathlib import Path

from bundle_build import (
    OUT,
    bundle_size,
    freezer_args,
    prepare_output,
    report_sizes,
    run,
    verify_resources,
)
from doctypes import EXE_NAME, ROOT, app_version, inno_registry_lines
from icons import render_pngs, write_ico


def pyinstaller_argv(out: Path, icon: Path) -> list[str]:
    """Return the Windows freezer command."""
    return [
        *freezer_args(out, EXE_NAME, icon),
        "--hidden-import",
        "pdf_signer.core.share.windows_mapi",
        str(ROOT / "packaging/launcher.py"),
    ]


def verify_bundle(app_dir: Path) -> None:
    """Check the executable, resource layout and uncompressed size."""
    executable = app_dir / f"{EXE_NAME}.exe"
    if not executable.is_file():
        raise FileNotFoundError(f"Missing bundled file: {executable}")
    verify_resources(app_dir / "_internal")
    bundle_size(app_dir)


def _compiler() -> Path:
    for variable in ("ProgramFiles(x86)", "ProgramFiles"):
        if directory := os.environ.get(variable):
            candidate = Path(directory) / "Inno Setup 6/ISCC.exe"
            if candidate.is_file():
                return candidate
    if command := shutil.which("ISCC.exe"):
        return Path(command)
    raise FileNotFoundError("ISCC.exe: install the pinned Inno Setup tool")


def build(out: Path = OUT) -> None:
    """Freeze the application and compile its installer."""
    if sys.platform != "win32" or platform.machine().lower() not in {"amd64", "x86_64"}:
        raise ValueError("The Windows installer requires an x64 Windows build host")
    prepare_output(out)
    compiler = _compiler()
    russian = compiler.parent / "Languages/Russian.isl"
    if not russian.is_file():
        raise FileNotFoundError(russian)
    icon = out / "pdf-signer.ico"
    write_ico(
        render_pngs(ROOT / "packaging/pdf-signer.svg", (16, 24, 32, 48, 64, 128, 256)),
        icon,
    )
    sys.stdout.write(run(pyinstaller_argv(out, icon)))
    app = out / "dist" / EXE_NAME
    verify_bundle(app)
    script = out / "pdf-signer.iss"
    script.write_text(
        Path(__file__).with_name(script.name).read_text(encoding="utf-8"),
        encoding="utf-8-sig",
    )
    (out / "associations.iss").write_text(
        "\n".join(inno_registry_lines()) + "\n", encoding="utf-8"
    )
    version = app_version()
    sys.stdout.write(run([str(compiler), f"/DAppVersion={version}", str(script)]))
    report_sizes(app, out / f"PDF-Signer-{version}-windows-x64-setup.exe")


if __name__ == "__main__":
    build()
