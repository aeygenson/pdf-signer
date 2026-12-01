"""Define the immutable content shared by extraction and writers."""

from dataclasses import dataclass
from enum import StrEnum


class ExportFormat(StrEnum):
    """Identify an output format by its filename suffix."""

    DOCX = "docx"
    XLSX = "xlsx"
    ODT = "odt"
    ODS = "ods"


@dataclass(frozen=True, slots=True)
class Run:
    """Represent a text span with its size in points."""

    text: str
    bold: bool
    italic: bool
    size: float


@dataclass(frozen=True, slots=True)
class Paragraph:
    """Collect the styled spans of one PDF text block."""

    runs: tuple[Run, ...]


@dataclass(frozen=True, slots=True)
class ImageBlock:
    """Hold an encoded image and its display dimensions in points."""

    data: bytes
    ext: str
    width_pt: float
    height_pt: float


@dataclass(frozen=True, slots=True)
class TableBlock:
    """Hold rows of text cells."""

    rows: tuple[tuple[str, ...], ...]


type Block = Paragraph | ImageBlock | TableBlock


@dataclass(frozen=True, slots=True)
class PageContent:
    """Hold ordered content and page dimensions in points."""

    width_pt: float
    height_pt: float
    blocks: tuple[Block, ...]


@dataclass(frozen=True, slots=True)
class ExportContent:
    """Hold extracted pages and counts of skipped objects."""

    pages: tuple[PageContent, ...]
    skipped_images: int
    skipped_tables: int
