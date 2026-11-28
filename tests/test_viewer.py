from pathlib import Path

import pymupdf
import pytest
from conftest import PdfFactory
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QTimer, QUrl
from PySide6.QtGui import QDropEvent, QImage, QWheelEvent
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from pytestqt.qtbot import QtBot

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.geometry import Rect
from pdf_signer.i18n import set_language
from pdf_signer.settings import Settings
from pdf_signer.themes import apply_theme
from pdf_signer.ui.main_window import MainWindow
from pdf_signer.ui.settings_dialog import SettingsDialog


def test_themes_and_dark_pages(qapp: QApplication, pdf_factory: PdfFactory) -> None:
    def color() -> str:
        return qapp.palette().window().color().name()

    apply_theme(qapp, "light")
    light = color()
    apply_theme(qapp, "dark")
    dark = color()
    assert light != dark
    apply_theme(qapp, "system")
    assert color() == (
        dark if qapp.styleHints().colorScheme() == Qt.ColorScheme.Dark else light
    )
    path = pdf_factory()
    before = path.read_bytes()
    document = PdfDocument.open(path)
    normal = document.render(1, 1).pixelColor(0, 0)
    inverted = document.render(1, 1, dark=True).pixelColor(0, 0)
    assert normal.red() == 255
    assert inverted.red() == 0
    document.close()
    assert path.read_bytes() == before


def test_long_strip_and_search(
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    path = pdf_factory(count=120)
    calls = []
    render = PdfDocument.render

    def tracked(
        self: PdfDocument,
        index: int,
        scale: float,
        dark: bool = False,  # noqa: FBT001, FBT002  # PY-DEF-3: Match PdfDocument.render so the test can instrument the existing entry point.
        **options: Rect | None,
    ) -> QImage:
        # The strip supplies a clip argument even when it renders a full page.
        if self.path == path and "clip" in options:
            calls.append((index, scale))
        return render(self, index, scale, dark, **options)

    monkeypatch.setattr(PdfDocument, "render", tracked)
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    window.show()
    assert window.open_pdf(path)
    qtbot.waitUntil(lambda: 0 in window.pages.renders.cache)
    assert window.document is not None
    assert window.document.page_count == 120
    assert {index for index, _ in calls} <= set(window.pages.nearby_pages())
    assert len(calls) < 10
    qtbot.waitUntil(lambda: 0 in window.thumbnails.model.pixmaps)
    window.pages.go_to(110)
    qtbot.waitUntil(lambda: 110 in window.pages.renders.cache)
    qtbot.waitUntil(lambda: 110 in window.thumbnails.model.pixmaps)
    assert window.thumbnails.model.current_row == window.pages.current_page
    window.pages.zoom_by(1.2)
    expected = window.pages.zoom * window.pages.viewport().devicePixelRatioF()
    qtbot.waitUntil(
        lambda: any(
            index == 110 and abs(scale - expected) < 1e-6 for index, scale in calls
        )
    )
    window.actions["find"].trigger()
    window.search_bar.input.setText("Signing")
    qtbot.keyClick(window.search_bar.input, Qt.Key.Key_Return)
    assert len(window.pages.highlights) == 3
    assert [page for page, _ in window.search_bar.results] == [0, 1, 4]
    window.actions["find_next"].trigger()
    assert window.search_bar.current == 1
    assert (
        window.pages.highlights[1].rect().height()
        > window.pages.highlights[1].rect().width()
    )
    assert not window.grab().isNull()
    qtbot.keyClick(window.search_bar.input, Qt.Key.Key_Escape)
    assert not window.pages.highlights


def test_thumbnail_size_follows_divider(
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    window.show()
    assert window.open_pdf(pdf_factory())
    panel = window.thumbnails
    view = panel.view
    model = panel.model
    initial_size = view.iconSize().width()
    assert initial_size >= 180

    handle = window.splitter.handle(1)
    for panel_width, direction in ((300, 1), (164, -1)):
        start = handle.rect().center()
        qtbot.mousePress(handle, Qt.MouseButton.LeftButton, pos=start)
        qtbot.mouseMove(handle, pos=start + QPoint(panel_width - panel.width(), 0))
        qtbot.mouseRelease(handle, Qt.MouseButton.LeftButton)

        def resized(direction: int = direction) -> bool:
            return direction * (view.iconSize().width() - initial_size) > 0

        qtbot.waitUntil(resized)
        size = view.iconSize().width()

        def preview_ready(size: int = size) -> bool:
            return (
                0 in model.pixmaps
                and model.pixmaps[0].height()
                >= size * view.viewport().devicePixelRatioF()
            )

        qtbot.waitUntil(preview_ready)
        assert (
            model.pixmaps[0].height() <= size * view.viewport().devicePixelRatioF() + 1
        )
        assert view.visualRect(model.index(0)).width() == view.viewport().width()

    qtbot.mouseClick(
        view.viewport(),
        Qt.MouseButton.LeftButton,
        pos=view.visualRect(model.index(1)).center(),
    )
    assert window.pages.current_page == 1


def test_drop_recent_and_live_language(
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    window.show()
    path = pdf_factory("a & b.pdf")
    mime = QMimeData()
    mime.setUrls(
        [QUrl.fromLocalFile(str(tmp_path / "other.txt")), QUrl.fromLocalFile(str(path))]
    )
    event = QDropEvent(
        QPointF(),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    window.dropEvent(event)
    assert window.document is not None
    assert window.document.path == path
    assert len(window.recent_menu.actions()) == 1
    memory = pymupdf.open()
    memory.new_page()
    window.set_document(PdfDocument(memory))
    assert window.windowTitle().startswith("Untitled")
    dialog = SettingsDialog(window.settings, window)
    dialog.changed.connect(window.apply_settings)
    try:
        dialog.language.setCurrentIndex(dialog.language.findData("ru"))
        assert window.windowTitle().startswith("Без имени")
        assert dialog.windowTitle() == "Настройки"
        window.recent_menu.actions()[0].trigger()
        assert window.document.path == path
    finally:
        set_language("en")


def test_menu_open_and_cursor_zoom(
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    path = pdf_factory()
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    window.show()

    def choose() -> None:
        dialog = QApplication.activeModalWidget()
        if isinstance(dialog, QFileDialog):
            dialog.selectFile(str(path))
            dialog.accept()

    QTimer.singleShot(0, choose)
    window.actions["open"].trigger()
    assert window.document is not None
    assert window.document.path == path
    view = window.pages
    view.zoom_by(1.2)
    view.go_to(1)
    cursor = view.viewport().rect().center()
    scene_point = view.mapToScene(cursor)
    zoom = view.zoom
    wheel = QWheelEvent(
        QPointF(cursor),
        QPointF(view.viewport().mapToGlobal(cursor)),
        QPoint(),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.ControlModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,  # noqa: FBT003  # PY-DEF-3: Qt receives the wheel inversion flag positionally.
    )
    QApplication.sendEvent(view.viewport(), wheel)
    assert view.zoom > zoom
    assert (view.mapFromScene(scene_point) - cursor).manhattanLength() <= 2
    view.renders.budget = 16 * 1024**2
    view.zoom_by(8 / view.zoom)
    qtbot.waitUntil(
        lambda: any(entry[0][3] is not None for entry in view.renders.cache.values())
    )
    entry = next(
        entry for entry in view.renders.cache.values() if entry[0][3] is not None
    )
    assert entry[0][0] == 8 * view.viewport().devicePixelRatioF()
    assert abs(entry[1].width() - entry[3].width() * entry[0][0]) <= 2
    assert entry[2] <= view.renders.budget


def test_failed_open_keeps_current_pdf(
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    window.show()
    assert window.open_pdf(pdf_factory())
    previous = window.document
    messages = []

    def dismiss() -> None:
        box = QApplication.activeModalWidget()
        if isinstance(box, QMessageBox):
            messages.append(box.text())
            box.buttons()[0].click()

    QTimer.singleShot(0, dismiss)
    assert not window.open_pdf(tmp_path / "missing.pdf")
    assert messages == ["The file does not exist."]
    assert window.document is previous
