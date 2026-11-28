from __future__ import annotations

from pathlib import Path

import pymupdf
from PySide6.QtGui import QImage

from .geometry import PageGeometry, Rect
from .links import PageLink, read_links
from .render import render_page
from .search import SearchHit, find_text


class PdfOpenError(Exception):
    pass


class PdfDocument:
    def __init__(self, document: pymupdf.Document, path: Path | None = None) -> None:
        self._document = document
        self.path = path
        if not document.is_pdf:
            raise PdfOpenError("error.invalid")
        if document.needs_pass:
            raise PdfOpenError("error.password")
        if not document.page_count:
            raise PdfOpenError("error.empty")
        self._geometry = [PageGeometry(page.cropbox.width, page.cropbox.height, page.rotation)
                          for page in document]

    @classmethod
    def open(cls, path: str | Path) -> PdfDocument:
        path = Path(path).absolute()
        try:
            document = pymupdf.open(path)
        except (FileNotFoundError, pymupdf.FileNotFoundError) as error:
            raise PdfOpenError("error.missing") from error
        except (OSError, ValueError, RuntimeError) as error:
            raise PdfOpenError("error.invalid") from error
        try:
            return cls(document, path)
        except (OSError, ValueError, RuntimeError) as error:
            document.close()
            raise PdfOpenError("error.invalid") from error
        except Exception:
            document.close()
            raise

    @property
    def page_count(self) -> int:
        return len(self._geometry)

    def geometry(self, index: int) -> PageGeometry:
        return self._geometry[index]

    def render(self, index: int, scale: float, dark: bool = False, *, clip: Rect | None = None) -> QImage:
        return render_page(self._document[index], scale, dark, clip)

    def search(self, text: str) -> list[SearchHit]:
        return find_text(self._document, text)

    def links(self, index: int) -> list[PageLink]:
        return read_links(self._document[index], self.geometry(index), self.page_count)

    def thumbnail(self, index: int, max_edge: float) -> QImage:
        return self.render(index, max_edge / max(self.geometry(index).display_size))

    def close(self) -> None:
        self._document.close()
