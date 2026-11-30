import os
from pathlib import Path
from typing import Protocol

import pymupdf
import pytest

if not os.environ.get("PDF_SIGNER_REAL_DESKTOP"):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for variable, directory in (
        ("HOME", "home"),
        ("USERPROFILE", "home"),
        ("APPDATA", "roaming"),
        ("LOCALAPPDATA", "local"),
    ):
        monkeypatch.setenv(variable, str(tmp_path / directory))
    for variable in ("XDG_CONFIG_HOME", "XDG_DATA_HOME"):
        monkeypatch.delenv(variable, raising=False)


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "real_desktop: requires a native Qt desktop")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if not os.environ.get("PDF_SIGNER_REAL_DESKTOP"):
        skip = pytest.mark.skip(
            reason="Set PDF_SIGNER_REAL_DESKTOP=1 for desktop tests"
        )
        for item in items:
            if item.get_closest_marker("real_desktop") is not None:
                item.add_marker(skip)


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
