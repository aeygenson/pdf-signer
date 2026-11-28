from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import QMenu

from ..settings import Settings


def populate_recent(menu: QMenu, settings: Settings, open_pdf: Callable[[Path], bool]) -> None:
    menu.clear()
    for filename in settings.recent_files:
        path = Path(filename)
        if path.is_file():
            action = menu.addAction(filename.replace("&", "&&"))
            action.triggered.connect(lambda checked=False, path=path: open_pdf(path))
    menu.setEnabled(bool(menu.actions()))
