"""Extract one bounded page at a time on the GUI thread."""

from collections.abc import Iterator
from contextlib import contextmanager
from operator import itemgetter
from typing import Final, TypedDict, TypeGuard, cast

import pymupdf

from .limits import MAX_IMAGE_BYTES, MAX_IMAGES, MAX_PDF_BYTES, Guard
from .marks import render_mark
from .model import (
    Block,
    ExportContent,
    ExportFormat,
    ExportJob,
    ImageBlock,
    PageContent,
    Paragraph,
    Run,
    TableBlock,
)
from .pictures import pictures
from .preflight import preflight
from .text_clean import CELL_LIMIT, PARAGRAPH_LIMIT, clean_text
from .verify import ExportError

_MAX_TEXT: Final = 5_000_000
_MAX_CELLS: Final = 200_000
_MAX_TABLES: Final = 50
_MAX_DRAWINGS: Final = 20_000
_MAX_TABLE_CANDIDATES: Final = 4_096
_MAX_BLOCKS: Final = 5_000

type LocatedBlock = tuple[pymupdf.Rect, Block]


class _Span(TypedDict):
    text: str
    flags: int
    size: float


class _Line(TypedDict):
    spans: list[_Span]


class _TextBlock(TypedDict):
    bbox: tuple[float, float, float, float]
    type: int
    lines: list[_Line]


class _Drawing(TypedDict):
    items: list[tuple[object, ...]]
    closePath: bool


def _within_drawing_budget(page: pymupdf.Page) -> bool:
    remaining = _MAX_DRAWINGS
    edges = 0

    def check(drawing: _Drawing) -> None:
        nonlocal remaining, edges
        if remaining < 0:
            return
        items = drawing.get("items", [])
        remaining -= max(1, len(items))
        if remaining >= 0:
            # MuPDF can emit four enclosing edges per path, a closing edge,
            # one edge per line and four per rectangle or quadrilateral.
            edges += 4 + int(drawing.get("closePath", False))
            for kind, *_ in items:
                edges += 1 if kind == "l" else 4 if kind in ("re", "qu") else 0

    # The callback avoids retaining all paths in memory before applying the cap.
    page.get_cdrawings(callback=check)
    if remaining < 0:
        return False
    # Splitting the edge count evenly between axes maximizes candidate pairs.
    if (edges // 2) * ((edges + 1) // 2) > _MAX_TABLE_CANDIDATES:
        raise ExportError("export.too_large")
    return True


def _paragraph(lines: list[_Line]) -> Paragraph:
    runs: list[Run] = []
    remaining = PARAGRAPH_LIMIT
    for index, line in enumerate(lines):
        separator = " " if index and runs else ""
        for span in line["spans"]:
            # Preserve whitespace at styled span boundaries.
            text = (separator + clean_text(f"x{span['text']}x")[1:-1])[:remaining]
            separator = ""
            if text:
                flags = span["flags"]
                size = min(72.0, max(6.0, round(span["size"] * 2) / 2))
                runs.append(Run(text, bool(flags & 16), bool(flags & 2), size))
                remaining -= len(text)
            if not remaining:
                return Paragraph(tuple(runs))
    return Paragraph(tuple(runs))


def _overlaps_table(box: pymupdf.Rect, tables: list[LocatedBlock]) -> bool:
    return any(
        (box & region).get_area() * 2 >= box.get_area() > 0 for region, _ in tables
    )


@contextmanager
def _pdf_errors() -> Iterator[None]:
    try:
        yield
    except MemoryError as error:
        raise ExportError("export.too_large") from error
    except (pymupdf.mupdf.FzErrorBase, OSError, RuntimeError, ValueError) as error:
        raise ExportError("export.failed") from error


class Extractor:
    """Own the snapshot and extract at most one page per caller's timer tick."""

    def __init__(self, job: ExportJob, guard: Guard) -> None:
        """Open and preflight the baked snapshot without decoding any images."""
        self._job = job
        self._guard = guard
        self._pages: list[PageContent] = []
        self._text = self._characters = self._cells = self._tables = 0
        self._images = self._image_bytes = 0
        self._skipped_images = self._skipped_tables = 0
        guard.check()
        if len(job.data) > MAX_PDF_BYTES:
            raise ExportError("export.too_large")
        with _pdf_errors():
            self._pdf: pymupdf.Document | None = pymupdf.open("pdf", job.data)
            try:
                preflight(self._pdf, guard)
                self.pages_total = int(self._pdf.page_count)
            except (
                Exception
            ):  # PY-ERR-2: Release the snapshot and propagate the original failure.
                self.close()
                raise

    def close(self) -> None:
        """Release the snapshot, allowing repeated calls."""
        if self._pdf is not None:
            self._pdf.close()
            self._pdf = None

    def step(self) -> bool:
        """Extract one page and return whether all pages are processed."""
        self._guard.check()
        index = len(self._pages)
        if index >= self.pages_total:
            return True
        if self._pdf is None:
            raise ExportError("export.failed")
        with _pdf_errors():
            self._append_page(self._pdf[index], index)
        self._guard.check()
        return len(self._pages) == self.pages_total

    def _append_page(self, page: pymupdf.Page, index: int) -> None:
        tables = self._get_tables(page)
        blocks = tables + self._get_text(page, tables)
        if self._job.fmt in (ExportFormat.DOCX, ExportFormat.ODT):
            blocks.extend(self._get_pictures(page, index))
        ordered = [(round(box.y0, 1), box.x0, block) for box, block in blocks]
        ordered.sort(key=itemgetter(0, 1))
        self._pages.append(
            PageContent(
                page.rect.width,
                page.rect.height,
                tuple(block for _, _, block in ordered[:_MAX_BLOCKS]),
            )
        )

    def _get_tables(self, page: pymupdf.Page) -> list[LocatedBlock]:
        self._guard.check()
        if not _within_drawing_budget(page):
            self._skipped_tables += 1
            return []
        self._guard.check()
        results: list[LocatedBlock] = []
        # Let MuPDF align the paths with text when it derotates the page.
        found = page.find_tables(use_layout=False)
        if found is None:
            raise ExportError("export.failed")
        for table in found.tables:
            self._guard.check()
            if table.row_count < 2 or table.col_count < 2:
                continue
            if self._tables >= _MAX_TABLES:
                self._skipped_tables += 1
                continue
            self._cells += table.row_count * table.col_count
            if self._cells > _MAX_CELLS:
                raise ExportError("export.too_large")
            rows = tuple(
                tuple(clean_text(value or "")[:CELL_LIMIT] for value in row)
                for row in table.extract()
            )
            for row in rows:
                for value in row:
                    self._count_text(value)
            self._tables += 1
            # Table detection reports displayed coordinates, including page rotation.
            results.append((pymupdf.Rect(table.bbox), TableBlock(rows)))
        return results

    def _count_text(self, text: str) -> None:
        self._text += len(text)
        if self._text > _MAX_TEXT:
            raise ExportError("export.too_large")

    def _get_text(
        self, page: pymupdf.Page, tables: list[LocatedBlock]
    ) -> list[LocatedBlock]:
        results: list[LocatedBlock] = []
        blocks = cast(
            list[_TextBlock],
            page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"],
        )
        for block in blocks:
            self._guard.check()
            if block["type"] != 0:
                continue
            for line in block["lines"]:
                for span in line["spans"]:
                    self._count_text(span["text"])
                    self._characters += sum(
                        not character.isspace() for character in span["text"]
                    )
            box = pymupdf.Rect(block["bbox"]) * page.rotation_matrix
            if len(results) < _MAX_BLOCKS and not _overlaps_table(box, tables):
                paragraph = _paragraph(block["lines"])
                if paragraph.runs:
                    results.append((box, paragraph))
        return results

    def _get_pictures(self, page: pymupdf.Page, index: int) -> Iterator[LocatedBlock]:
        for box, image in pictures(page, self._guard):
            if self._keep_image(image):
                yield box, image
        for mark in self._job.marks:
            if mark.page_index == index:
                self._guard.check()
                image = render_mark(mark)
                if self._keep_image(image):
                    yield pymupdf.Rect(mark.box), image

    def _keep_image(self, image: ImageBlock | None) -> TypeGuard[ImageBlock]:
        if (
            image is None
            or self._images == MAX_IMAGES
            or self._image_bytes + len(image.data) > MAX_IMAGE_BYTES
        ):
            self._skipped_images += 1
            return False
        self._images += 1
        self._image_bytes += len(image.data)
        return True

    def content(self) -> ExportContent:
        """Return final content after checking the export format's prerequisites."""
        self._guard.check()
        if len(self._pages) != self.pages_total:
            raise ExportError("export.failed")
        if self._characters < 20:
            key = "export.empty" if self._job.had_whiteouts else "export.no_text"
            raise ExportError(key)
        if self._job.fmt in (ExportFormat.XLSX, ExportFormat.ODS) and not self._tables:
            raise ExportError("export.no_tables")
        if not any(page.blocks for page in self._pages):
            raise ExportError("export.empty")
        return ExportContent(
            tuple(self._pages), self._skipped_images, self._skipped_tables
        )
