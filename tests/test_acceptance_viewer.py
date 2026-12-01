from time import perf_counter
from typing import Final

from conftest import PdfFactory
from pytestqt.qtbot import QtBot

from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow

# Generous for CI runners.
OPEN_SECONDS: Final = 30
SCROLL_SECONDS: Final = 20


def test_open_and_scroll_120_pages(qtbot: QtBot, pdf_factory: PdfFactory) -> None:
    path = pdf_factory(count=120)
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    window.show()
    view = window.pages
    started = perf_counter()
    assert window.open_pdf(path)
    qtbot.waitUntil(lambda: 0 in view.renders.cache, timeout=OPEN_SECONDS * 1000)
    elapsed = perf_counter() - started
    assert elapsed < OPEN_SECONDS, f"Open and first render took {elapsed:.2f} s"

    started = perf_counter()
    view.go_to(109)
    qtbot.waitUntil(lambda: 109 in view.renders.cache, timeout=SCROLL_SECONDS * 1000)
    bar = view.verticalScrollBar()
    for step in range(1, 11):
        bar.setValue(bar.maximum() * step // 10)
        current = view.current_page

        def rendered(index: int = current) -> bool:
            return index in view.renders.cache

        qtbot.waitUntil(rendered, timeout=SCROLL_SECONDS * 1000)
    elapsed = perf_counter() - started
    assert elapsed < SCROLL_SECONDS, f"Jump and scroll took {elapsed:.2f} s"
    assert bar.value() == bar.maximum()
