"""Convert a private copy of a Word or LibreOffice document to PDF."""

import logging
import shutil
import stat
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from tempfile import mkdtemp
from threading import Event
from time import monotonic, sleep
from typing import Final

import pymupdf

from .convert_archive import is_writer_archive
from .convert_types import CONVERTIBLE_SUFFIXES, ConverterUnavailable, OfficeConverter
from .convert_types import ConvertCancelled as ConvertCancelled
from .convert_types import ConvertError as ConvertError
from .converter_find import Converter, find_converters, missing_converter_key
from .office.libreoffice import LibreOfficeConverter

CONVERT_TIMEOUT: Final = 120.0
_WORD_PREFIXES: Final = (
    b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",
    b"\xdb\xa5",
    b"\xdc\xa5",
    b"\xec\xa5",
)
log = logging.getLogger(__name__)


def is_convertible(path: Path) -> bool:
    """Return whether the filename suffix is supported by the converter."""
    return path.suffix.lower() in CONVERTIBLE_SUFFIXES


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


def _has_office_format(source: Path) -> bool:
    # Guard against plain-text fallback and let LibreOffice detect the format.
    with source.open("rb") as stream:
        header = stream.read(32)
    return (
        header.startswith(_WORD_PREFIXES)
        or header.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(rb"{\rtf")
        or is_writer_archive(source)
    )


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


@contextmanager
def _workspace() -> Iterator[Path]:
    directory = Path(mkdtemp(prefix="pdf-signer-convert-")).absolute()
    try:
        yield directory
    finally:
        for attempt in range(5):
            try:
                shutil.rmtree(directory)
            except OSError:
                if attempt == 4:
                    log.warning("Conversion workspace cleanup failed")
                else:
                    sleep(0.1)
            else:
                break


def _convert(
    converters: Sequence[OfficeConverter],
    source: Path,
    workspace: Path,
    cancel: Event | None,
    deadline: float,
) -> bytes:
    copied = workspace / "in" / source.name
    outdir = workspace / "out"
    if cancel is not None and cancel.is_set():
        raise ConvertCancelled
    copied.parent.mkdir()
    _copy_source(source, copied)
    if not is_convertible(copied) or not _has_office_format(copied):
        raise ConvertError("convert.failed")
    for converter in converters:
        if cancel is not None and cancel.is_set():
            raise ConvertCancelled
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise ConvertError("convert.timeout")
        outdir.mkdir()
        try:
            converter.convert(copied, outdir, cancel, timeout=remaining)
        except ConverterUnavailable:
            # A partial export must never be accepted from a subsequent attempt.
            shutil.rmtree(outdir)
        else:
            return _read_pdf(outdir / copied.with_suffix(".pdf").name)
    raise ConvertError("convert.unavailable")


def _select_converters(
    converter: Converter | OfficeConverter | None, suffix: str
) -> list[OfficeConverter]:
    if isinstance(converter, Converter):
        return [LibreOfficeConverter(converter)]
    if converter is not None:
        return [converter]
    converters = find_converters(suffix)
    if not converters:
        raise ConvertError(missing_converter_key())
    return converters


def convert_to_pdf(
    source: Path,
    *,
    cancel: Event | None = None,
    timeout: float = CONVERT_TIMEOUT,
    converter: Converter | OfficeConverter | None = None,
) -> bytes:
    """Return a validated PDF and clean up the temporary workspace."""
    deadline = monotonic() + timeout
    outcome = "failed"
    suffix = source.suffix.lower() if is_convertible(source) else "unsupported"
    try:
        converters = _select_converters(converter, source.suffix.lower())
        with _workspace() as directory:
            data = _convert(converters, source, directory, cancel, deadline)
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
