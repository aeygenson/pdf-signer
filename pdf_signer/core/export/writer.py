"""Build and atomically commit export files without using MuPDF."""

from dataclasses import dataclass
from pathlib import Path

from pdf_signer.core.fsutil import atomic_write_bytes

from .limits import MAX_OUTPUT_BYTES, Guard
from .model import ExportContent, ExportFormat
from .verify import ExportError, verify_package
from .write_odf import build_ods, build_odt


@dataclass(frozen=True, slots=True)
class ExportResult:
    """Hold the finished package and extraction's skipped-object counts."""

    data: bytes
    skipped_images: int
    skipped_tables: int


def build_export(
    content: ExportContent, fmt: ExportFormat, sheet_prefix: str, guard: Guard
) -> ExportResult:
    """Serialize the content, checking the job before and after serialization."""
    guard.check()
    if fmt is ExportFormat.DOCX:
        import pdf_signer.core.export.write_docx as word  # noqa: PLC0415  # PY-IMP-5: Defer heavy imports.

        data = word.build_docx(content)
    elif fmt is ExportFormat.XLSX:
        import pdf_signer.core.export.write_xlsx as excel  # noqa: PLC0415  # PY-IMP-5: Defer heavy imports.

        data = excel.build_xlsx(content, sheet_prefix)
    elif fmt is ExportFormat.ODT:
        data = build_odt(content)
    else:
        data = build_ods(content, sheet_prefix)
    guard.check()
    if len(data) > MAX_OUTPUT_BYTES:
        raise ExportError("export.too_large")
    return ExportResult(data, content.skipped_images, content.skipped_tables)


def write_export(
    result: ExportResult,
    fmt: ExportFormat,
    target: Path,
    *,
    private: bool,
    source: Path | None = None,
) -> None:
    """Verify the staging file before replacing the selected target."""
    check_destination(target, source)
    try:
        atomic_write_bytes(
            target,
            result.data,
            mode=0o600 if private else None,
            verify=lambda path: verify_package(path, fmt),
            private_export=private,
            preserve_windows_dacl=True,
        )
    except OSError as error:
        raise ExportError("export.write_failed") from error


def check_destination(target: Path, source: Path | None) -> None:
    """Reject a destination that resolves to the source or shares its identity."""
    if source is None:
        return
    try:
        same = target.resolve() == source.resolve() or (
            target.exists() and source.exists() and target.samefile(source)
        )
    except (OSError, RuntimeError, ValueError) as error:
        raise ExportError("export.write_failed") from error
    if same:
        raise ExportError("save.same_file")
