"""Populate the menu of recently opened documents."""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import QMenu

from pdf_signer.settings import Settings


def populate_recent(
    menu: QMenu, settings: Settings, open_pdf: Callable[[Path], bool]
) -> None:
    """Replace menu entries with recent paths that still exist."""
    menu.clear()
    for filename in settings.recent_files:
        path = Path(filename)
        if path.is_file():
            action = menu.addAction(filename.replace("&", "&&"))
            action.triggered.connect(lambda _checked=False, path=path: open_pdf(path))
    menu.setEnabled(bool(menu.actions()))
