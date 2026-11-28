import os
from pathlib import Path
from typing import Protocol

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pymupdf
import pytest


class PdfFactory(Protocol):
    def __call__(
        self, name: str = ..., count: int = ..., **save_options: object
    ) -> Path: ...


@pytest.fixture
def pdf_factory(tmp_path: Path) -> PdfFactory:
    def create(
        name: str = "sample.pdf", count: int = 5, **save_options: object
    ) -> Path:
        path = tmp_path / name
        with pymupdf.open() as document:
            for index in range(count):
                page = document.new_page(width=420, height=620)
                if index == 4:
                    page.set_cropbox(pymupdf.Rect(24, 36, 390, 580))
                if index in (0, 1, 4):
                    page.insert_text((48, 72), "Signing sample")
                page.insert_text((48, 108), f"Page {index + 1}")
                if index < 4:
                    page.set_rotation(index * 90)
            document.save(path, **save_options)
        return path

    return create
