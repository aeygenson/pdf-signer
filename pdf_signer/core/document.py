from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pymupdf
from PySide6.QtGui import QImage

from .geometry import PageGeometry, Rect
from .links import PageLink, read_links
from .render import render_page
from .search import SearchHit, find_text


class PdfOpenError(Exception):
    pass


class PdfPasswordError(PdfOpenError):
    def __init__(self, *, wrong: bool) -> None:
        super().__init__("error.password")
        self.wrong = wrong


class PdfDocument:
    def __init__(self, document: pymupdf.Document, path: Path | None = None) -> None:
        self._document = document
        self.path = path
        if not document.is_pdf:
            raise PdfOpenError("error.invalid")
        if not document.page_count:
            raise PdfOpenError("error.empty")
        self._geometry = [PageGeometry(page.cropbox.width, page.cropbox.height, page.rotation)
                          for page in document]
        self.order = tuple(range(len(self._geometry)))
        self.suggested_path: Path | None = None
        self.was_encrypted = document.xref_get_key(-1, "Encrypt")[0] != "null"

    @classmethod
    def open(cls, path: str | Path, password: str | None = None) -> PdfDocument:
        path = Path(path).absolute()
        try:
            document = pymupdf.open(path)
        except (FileNotFoundError, pymupdf.FileNotFoundError) as error:
            raise PdfOpenError("error.missing") from error
        except (OSError, ValueError, RuntimeError, pymupdf.mupdf.FzErrorBase) as error:
            raise PdfOpenError("error.invalid") from error
        try:
            if document.needs_pass:
                if password is None:
                    raise PdfPasswordError(wrong=False)
                if not document.authenticate(password):
                    raise PdfPasswordError(wrong=True)
            return cls(document, path)
        except (OSError, ValueError, RuntimeError, pymupdf.mupdf.FzErrorBase) as error:
            document.close()
            raise PdfOpenError("error.invalid") from error
        except Exception:
            document.close()
            raise

    @property
    def page_count(self) -> int:
        return len(self.order)

    def source_index(self, index: int) -> int:
        return self.order[index]

    def display_index(self, source: int) -> int | None:
        try:
            return self.order.index(source)
        except ValueError:
            return None

    def geometry(self, index: int) -> PageGeometry:
        return self._geometry[self.source_index(index)]

    def rotation(self, index: int) -> int:
        return self.geometry(index).rotation

    def rotate(self, index: int, delta: int) -> None:
        if delta not in (-90, 90):
            raise ValueError("Rotation must be a quarter turn")
        self.set_rotations({self.source_index(index): (self.rotation(index) + delta) % 360})

    def set_rotations(self, rotations: dict[int, int]) -> None:
        previous = {source: self._geometry[source] for source in rotations}
        updated = {source: replace(geometry, rotation=rotations[source])
                   for source, geometry in previous.items()}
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
        source = self.source_index(index)
        self.set_order(tuple(page for page in self.order if page != source))
        return source

    def restore(self, source: int, position: int) -> None:
        if not 0 <= position <= self.page_count:
            raise ValueError("Invalid page position")
        self.set_order(self.order[:position] + (source,) + self.order[position:])

    def set_order(self, order: tuple[int, ...]) -> None:
        if (not order or len(set(order)) != len(order)
                or any(not 0 <= page < len(self._geometry) for page in order)):
            raise ValueError("Invalid page order")
        self.order = order

    def export_bytes(self) -> bytes:
        return self._document.tobytes(encryption=pymupdf.PDF_ENCRYPT_NONE, garbage=0)

    def render(self, index: int, scale: float, dark: bool = False, *, clip: Rect | None = None) -> QImage:
        return render_page(self._document[self.source_index(index)], scale, dark, clip)

    def search(self, text: str) -> list[SearchHit]:
        return find_text(self._document, text, self.order)

    def links(self, index: int) -> list[PageLink]:
        links = read_links(self._document[self.source_index(index)], self.geometry(index), len(self._geometry))
        return [replace(link, destination=destination) if link.destination is not None else link
                for link in links
                if link.destination is None or (destination := self.display_index(link.destination)) is not None]

    def thumbnail(self, index: int, max_edge: float) -> QImage:
        return self.render(index, max_edge / max(self.geometry(index).display_size))

    def close(self) -> None:
        self._document.close()
