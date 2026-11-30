"""Collect PyMuPDF runtime data without layout models or development headers."""

from collections.abc import Callable
from importlib import import_module
from typing import cast

collect_data_files = cast(
    Callable[..., list[tuple[str, str]]],
    import_module("PyInstaller.utils.hooks").collect_data_files,
)
datas = collect_data_files("pymupdf", excludes=["layout/**", "mupdf-devel/**"])
