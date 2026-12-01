"""Share resource collection and validation across native builds."""

import os
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from doctypes import ROOT

from pdf_signer.ui.icons import ICON_FILES

OUT: Final = ROOT / "build-out"
MAX_SIZE: Final = 450 * 1024**2
RESOURCES: Final = ROOT / "pdf_signer/resources"
NOTICES: Final = ("LICENSE", "THIRD_PARTY.md")
EXCLUDED: Final = (
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DExtras",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "pymupdf.layout",
    "pymupdf4llm",
    "onnxruntime",
    "numpy",
)


def run(argv: Sequence[str], *, timeout: int = 600) -> str:
    """Run a packaging tool and propagate its failure."""
    return subprocess.run(  # noqa: S603  # PY-SEC-2: Tool arguments are passed separately.
        argv, cwd=ROOT, check=True, stdout=subprocess.PIPE, text=True, timeout=timeout
    ).stdout


def prepare_output(out: Path) -> None:
    """Reset the build output before starting a new build."""
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()


def freezer_args(out: Path, name: str, icon: Path) -> list[str]:
    """Return the common PyInstaller invocation without its entry point."""
    argv = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onedir",
        "--windowed",
        "--noconfirm",
        "--clean",
        "--noupx",
        "--name",
        name,
        "--icon",
        str(icon),
        "--paths",
        str(ROOT),
        "--additional-hooks-dir",
        str(ROOT / "packaging/hooks"),
        "--distpath",
        str(out / "dist"),
        "--workpath",
        str(out / "work"),
        "--specpath",
        str(out),
        "--add-data",
        f"{RESOURCES}:pdf_signer/resources",
    ]
    for notice in NOTICES:
        argv.extend(("--add-data", f"{ROOT / notice}:."))
    for module in EXCLUDED:
        argv.extend(("--exclude-module", module))
    return argv


def verify_resources(data: Path) -> None:
    """Check the files applications resolve relative to their modules."""
    resources = data / "pdf_signer/resources"
    paths = [
        *(data / notice for notice in NOTICES),
        resources / "fonts/DejaVuSans.ttf",
        data / "docx/templates/default.docx",
        *(resources / "icons" / f"{name}.svg" for name in ICON_FILES.values()),
    ]
    # Compare with the source inventory, including every font's OFL notice.
    paths.extend(
        resources / path.relative_to(RESOURCES)
        for path in (RESOURCES / "fonts/handwriting").rglob("*")
        if path.is_file()
    )
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(f"Missing bundled file: {path}")


def bundle_size(bundle: Path) -> int:
    """Measure real bytes and enforce the uncompressed bundle limit."""
    size = sum(
        path.stat().st_size
        for path in bundle.rglob("*")
        if not path.is_symlink() and path.is_file()
    )
    if size > MAX_SIZE:
        raise ValueError(f"{bundle.name}: {size:,} bytes exceeds 450 MiB")
    return size


def report_sizes(bundle: Path, artifact: Path) -> None:
    """Report measured bundle and installer sizes in the workflow summary."""
    lines = (
        f"- {bundle.name}: {bundle_size(bundle) / 1024**2:.1f} MiB\n"
        f"- {artifact.name}: {artifact.stat().st_size / 1024**2:.1f} MiB\n"
    )
    sys.stdout.write(lines)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a", encoding="utf-8") as stream:
            stream.write(lines)
