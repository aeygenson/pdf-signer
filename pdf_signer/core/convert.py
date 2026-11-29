"""Convert a private copy of a Word or LibreOffice document to PDF."""

import logging
import shutil
import stat
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from typing import Final
from zipfile import is_zipfile

import pymupdf

from .converter_find import Converter, find_converter
from .share.runner import TreeOutcome, run_tree

CONVERTIBLE_SUFFIXES: Final = frozenset({".docx", ".doc", ".odt", ".rtf"})
CONVERT_TIMEOUT: Final = 120.0
_PROFILE_SETTINGS: Final = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
 <item oor:path="/org.openoffice.Office.Common/Security/Scripting">
  <prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop>
 </item>
</oor:items>
"""
_WORD_PREFIXES: Final = (
    b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",
    b"\xdb\xa5",
    b"\xdc\xa5",
    b"\xec\xa5",
)
log = logging.getLogger(__name__)


class ConvertError(Exception):
    """Report a conversion failure using a translation key."""

    def __init__(self, key: str) -> None:
        """Record the message key shown by the UI."""
        super().__init__(key)
        self.key = key


class ConvertCancelled(Exception):  # noqa: N818  # PY-NAME-3: Approved cancellation interface.
    """Signal that the caller cancelled conversion."""


def is_convertible(path: Path) -> bool:
    """Return whether the filename suffix is supported by the converter."""
    return path.suffix.lower() in CONVERTIBLE_SUFFIXES


def build_argv(
    converter: Converter, profile: Path, outdir: Path, source: Path
) -> list[str]:
    """Build the conversion command using absolute workspace paths."""
    return converter.argv(
        [
            f"-env:UserInstallation={profile.as_uri()}",
            "--headless",
            "--invisible",
            "--norestore",
            "--nolockcheck",
            "--nodefault",
            "--nologo",
            "--convert-to",
            "pdf",
            "--outdir",
            str(outdir),
            str(source),
        ],
        profile.parent,
    )


def _copy_source(source: Path, target: Path) -> None:
    try:
        source_stat = source.stat()
    except FileNotFoundError as error:
        raise ConvertError("error.missing") from error
    if not stat.S_ISREG(source_stat.st_mode):
        raise ConvertError("convert.failed")
    try:
        shutil.copyfile(source, target)
    except FileNotFoundError as error:
        raise ConvertError("error.missing") from error


def _matches_format(source: Path) -> bool:
    # LibreOffice can import a damaged or mislabeled input as plain text.
    suffix = source.suffix.lower()
    if suffix in {".docx", ".odt"}:
        return is_zipfile(source)
    with source.open("rb") as stream:
        header = stream.read(32)
    if suffix == ".doc":
        return header.startswith(_WORD_PREFIXES)
    return suffix == ".rtf" and header.removeprefix(
        b"\xef\xbb\xbf"
    ).lstrip().startswith(rb"{\rtf")


def _read_pdf(expected: Path) -> bytes:
    if not expected.is_file():
        candidates = tuple(expected.parent.glob("*.pdf"))
        if len(candidates) != 1:
            raise ConvertError("convert.failed")
        (expected,) = candidates
    data = expected.read_bytes()
    if not data:
        raise ConvertError("convert.failed")
    with pymupdf.open(stream=data) as pdf:
        valid = pdf.is_pdf and not pdf.needs_pass and pdf.page_count >= 1
    if not valid:
        raise ConvertError("convert.failed")
    return data


def _convert(
    converter: Converter,
    source: Path,
    workspace: Path,
    cancel: Event | None,
    timeout: float,
) -> bytes:
    copied = workspace / "in" / source.name
    outdir = workspace / "out"
    profile = workspace / "profile"
    user = profile / "user"
    if cancel is not None and cancel.is_set():
        raise ConvertCancelled
    copied.parent.mkdir()
    outdir.mkdir()
    user.mkdir(parents=True)
    _copy_source(source, copied)
    if not _matches_format(copied):
        raise ConvertError("convert.failed")
    (user / "registrymodifications.xcu").write_text(_PROFILE_SETTINGS, encoding="utf-8")
    result = run_tree(
        build_argv(converter, profile, outdir, copied), timeout=timeout, cancel=cancel
    )
    if result.outcome == TreeOutcome.CANCELLED:
        raise ConvertCancelled
    if result.outcome == TreeOutcome.TIMEOUT:
        raise ConvertError("convert.timeout")
    if result.outcome != TreeOutcome.DONE or result.returncode != 0:
        raise ConvertError("convert.failed")
    return _read_pdf(outdir / copied.with_suffix(".pdf").name)


def convert_to_pdf(
    source: Path,
    *,
    cancel: Event | None = None,
    timeout: float = CONVERT_TIMEOUT,
    converter: Converter | None = None,
) -> bytes:
    """Return a validated PDF and remove the temporary workspace before returning."""
    outcome = "failed"
    suffix = source.suffix.lower() if is_convertible(source) else "unsupported"
    try:
        converter = converter or find_converter()
        if converter is None:
            raise ConvertError("convert.missing")  # noqa: TRY301  # PY-ERR-8: Share outcome logging.
        with TemporaryDirectory(prefix="pdf-signer-convert-") as directory:
            data = _convert(
                converter, source, Path(directory).absolute(), cancel, timeout
            )
    except ConvertCancelled:
        outcome = "cancelled"
        raise
    except ConvertError as error:
        outcome = error.key
        raise
    except (OSError, ValueError, RuntimeError, pymupdf.mupdf.FzErrorBase) as error:
        raise ConvertError("convert.failed") from error
    else:
        outcome = "done"
        return data
    finally:
        log.info("Conversion of %s finished: %s", suffix, outcome)
