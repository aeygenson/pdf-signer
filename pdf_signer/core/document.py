"""Open PDFs and manage their display order, geometry and rendering."""

from collections.abc import Iterable
from dataclasses import replace
from os import fstat
from pathlib import Path
from stat import S_ISREG
from typing import Final, cast

import pymupdf
from PySide6.QtGui import QImage

from .forms import FormDocument
from .geometry import PageGeometry, Rect
from .links import PageLink, read_links
from .pagetext import PageText, read_page_text
from .platform import HostOs, current_os
from .render import render_page
from .search import SearchHit, find_text
from .share.saved_file import SavedFile

WINDOWS_PDF_LIMIT: Final = 128 * 1024 * 1024


def reopen_limit_exceeded(size: int) -> bool:
    """Return whether Windows cannot reopen a PDF of this byte size."""
    return current_os() is HostOs.WINDOWS and size > WINDOWS_PDF_LIMIT


class PdfOpenError(Exception):
    """Report a PDF open failure with a translation key."""


class PdfPasswordError(PdfOpenError):
    """Distinguish a missing PDF password from an incorrect one."""

    def __init__(self, *, wrong: bool) -> None:
        """Record whether the supplied password was rejected."""
        super().__init__("error.password")
        self.wrong = wrong


def _open_windows_pdf(path: Path) -> pymupdf.Document:
    # A file-backed MuPDF stream blocks atomic replacement on Windows.
    try:
        with path.open("rb") as source:
            info = fstat(source.fileno())
            if not S_ISREG(info.st_mode):
                raise PdfOpenError("error.invalid")
            if reopen_limit_exceeded(info.st_size):
                raise PdfOpenError("error.pdf_too_large")
            data = source.read(info.st_size + 1)
        if len(data) != info.st_size:
            raise PdfOpenError("error.invalid")
        return pymupdf.open(stream=data, filetype=path.suffix.strip("."))
    except MemoryError as error:
        raise PdfOpenError("error.pdf_memory") from error


class PdfDocument:
    """Track the display state of an open PDF."""

    def __init__(self, document: pymupdf.Document, path: Path | None = None) -> None:
        """Validate the open PDF and record each source page's geometry."""
        self._document = document
        self.path = path
        self.saved_file: SavedFile | None = None
        if not document.is_pdf:
            raise PdfOpenError("error.invalid")
        if not document.page_count:
            raise PdfOpenError("error.empty")
        # PyMuPDF supports sequence iteration but its annotations omit it.
        pages = cast(Iterable[pymupdf.Page], document)
        self._geometry = [
            PageGeometry(page.cropbox.width, page.cropbox.height, page.rotation)
            for page in pages
        ]
        self.order = tuple(range(len(self._geometry)))
        self.suggested_path: Path | None = None
        self.converted_from: Path | None = None
        self.was_encrypted = document.xref_get_key(-1, "Encrypt")[0] != "null"
        self.forms = FormDocument(document)

    @classmethod
    def open(cls, path: str | Path, password: str | None = None) -> PdfDocument:
        """Open and authenticate a PDF, closing it if initialization fails."""
        path = Path(path).absolute()
        saved_file = SavedFile.read(path)
        try:
            if current_os() == HostOs.WINDOWS:
                document = _open_windows_pdf(path)
            else:
                document = pymupdf.open(path)
        except (FileNotFoundError, pymupdf.FileNotFoundError) as error:
            raise PdfOpenError("error.missing") from error
        except (OSError, ValueError, RuntimeError, pymupdf.mupdf.FzErrorBase) as error:
            raise PdfOpenError("error.invalid") from error
        try:
            if document.needs_pass:
                if password is None:
                    raise PdfPasswordError(wrong=False)  # noqa: TRY301  # PY-ERR-8: Share the open failure cleanup.
                if not document.authenticate(password):
                    raise PdfPasswordError(wrong=True)  # noqa: TRY301  # PY-ERR-8: Share the open failure cleanup.
            opened = cls(document, path)
        except (OSError, ValueError, RuntimeError, pymupdf.mupdf.FzErrorBase) as error:
            document.close()
            raise PdfOpenError("error.invalid") from error
        except Exception:  # PY-ERR-2: Close the document, then propagate the failure.
            document.close()
            raise
        if saved_file == SavedFile.read(path):
            opened.saved_file = saved_file
        return opened

    @classmethod
    def from_converted(cls, data: bytes, source: Path) -> PdfDocument:
        """Open converted bytes as an unsaved document alongside the source."""
        try:
            document = pymupdf.open(stream=data, filetype="pdf")
        except (OSError, ValueError, RuntimeError, pymupdf.mupdf.FzErrorBase) as error:
            raise PdfOpenError("error.invalid") from error
        try:
            opened = cls(document)
        except (OSError, ValueError, RuntimeError, pymupdf.mupdf.FzErrorBase) as error:
            document.close()
            raise PdfOpenError("error.invalid") from error
        except (
            Exception
        ):  # PY-ERR-2: Close the document before propagating the failure.
            document.close()
            raise
        opened.converted_from = source.absolute()
        opened.suggested_path = opened.converted_from.with_suffix(".pdf")
        return opened

    @property
    def page_count(self) -> int:
        """Return the number of displayed pages."""
        return len(self.order)

    def source_index(self, index: int) -> int:
        """Map a display index to its source page index."""
        return self.order[index]

    def display_index(self, source: int) -> int | None:
        """Return the source page's display index, or None if it was deleted."""
        try:
            return self.order.index(source)
        except ValueError:
            return None

    def geometry(self, index: int) -> PageGeometry:
        """Return a displayed page's geometry in PDF points."""
        return self._geometry[self.source_index(index)]

    def rotation(self, index: int) -> int:
        """Return a displayed page's rotation in degrees."""
        return self.geometry(index).rotation

    def rotate(self, index: int, delta: int) -> None:
        """Turn a displayed page 90 degrees clockwise or counterclockwise."""
        if delta not in (-90, 90):
            raise ValueError("Rotation must be a quarter turn")
        self.set_rotations(
            {self.source_index(index): (self.rotation(index) + delta) % 360}
        )

    def set_rotations(self, rotations: dict[int, int]) -> None:
        """Apply new angles by source index and roll back partial changes."""
        previous = {source: self._geometry[source] for source in rotations}
        updated = {
            source: replace(geometry, rotation=rotations[source])
            for source, geometry in previous.items()
        }
        applied = []
        try:
            for source, geometry in updated.items():
                if previous[source] != geometry:
                    self._document[source].set_rotation(geometry.rotation)
                    applied.append(source)
        except (RuntimeError, pymupdf.mupdf.FzErrorBase) as error:
            for source in reversed(applied):
                self._document[source].set_rotation(previous[source].rotation)
            raise RuntimeError("Could not rotate PDF pages") from error
        for source in applied:
            self._geometry[source] = updated[source]

    def delete(self, index: int) -> int:
        """Remove a displayed page from the order and return its source index."""
        source = self.source_index(index)
        self.set_order(tuple(page for page in self.order if page != source))
        return source

    def restore(self, source: int, position: int) -> None:
        """Restore a source page at the given display position."""
        if not 0 <= position <= self.page_count:
            raise ValueError("Invalid page position")
        self.set_order((*self.order[:position], source, *self.order[position:]))

    def set_order(self, order: tuple[int, ...]) -> None:
        """Validate and replace the sequence of displayed source pages."""
        if (
            not order
            or len(set(order)) != len(order)
            or any(not 0 <= page < len(self._geometry) for page in order)
        ):
            raise ValueError("Invalid page order")
        self.order = order

    def pdf_for_export(self) -> pymupdf.Document:
        """Borrow the live PDF for read-only export preflight on the GUI thread."""
        return self._document

    def export_bytes(self) -> bytes:
        """Serialize the open PDF without encryption for the save pipeline."""
        data = self._document.tobytes(encryption=pymupdf.PDF_ENCRYPT_NONE, garbage=0)
        return cast(bytes, data)

    def render(
        self,
        index: int,
        scale: float,
        *,
        dark: bool = False,
        clip: Rect | None = None,
    ) -> QImage:
        """Render a displayed page at the given pixels per PDF point."""
        return render_page(
            self._document[self.source_index(index)], scale, dark=dark, clip=clip
        )

    def page_text(self, index: int) -> PageText:
        """Extract positioned text from a displayed page."""
        return read_page_text(self._document[self.source_index(index)])

    def search(self, text: str) -> list[SearchHit]:
        """Find text on the currently displayed pages."""
        return find_text(self._document, text, self.order)

    def links(self, index: int) -> list[PageLink]:
        """Return links with internal targets mapped to visible pages."""
        links = read_links(
            self._document[self.source_index(index)],
            self.geometry(index),
            len(self._geometry),
        )
        return [
            replace(link, destination=destination)
            if link.destination is not None
            else link
            for link in links
            if link.destination is None
            or (destination := self.display_index(link.destination)) is not None
        ]

    def thumbnail(self, index: int, max_edge: float) -> QImage:
        """Render the page with its longest edge scaled to a pixel limit."""
        return self.render(index, max_edge / max(self.geometry(index).display_size))

    def close(self) -> None:
        """Release the underlying PDF document."""
        self._document.close()
