from pathlib import Path

import pytest
from conftest import PdfFactory
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QToolButton
from pytestqt.qtbot import QtBot

from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow


def open_window(
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> MainWindow:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    window = MainWindow(Settings())
    qtbot.addWidget(window)
    window.show()
    qtbot.waitUntil(window.isActiveWindow)
    assert window.open_pdf(pdf_factory(count=20))
    return window


def test_panel_visibility_preserves_top_page(
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    window = open_window(qtbot, pdf_factory, monkeypatch, tmp_path)
    pages = window.pages
    pages.go_to(8)
    top_page = pages.page_at_top()
    width, zoom = pages.viewport().width(), pages.zoom
    panel_width = window.thumbnails.width()
    qtbot.keyClick(window, Qt.Key.Key_F4)
    qtbot.waitUntil(lambda: pages.viewport().width() > width and pages.zoom > zoom)
    assert pages.page_at_top() == top_page
    assert not window.actions["thumbnails"].isChecked()
    button = window.toolbar.widgetForAction(window.actions["thumbnails"])
    assert isinstance(button, QToolButton)
    button.click()
    qtbot.waitUntil(lambda: pages.viewport().width() == width and pages.zoom == zoom)
    assert pages.page_at_top() == top_page
    assert window.thumbnails.width() == panel_width


def test_divider_collapse_and_resize_modes(
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    window = open_window(qtbot, pdf_factory, monkeypatch, tmp_path)
    pages = window.pages
    pages.fit("fit_page")
    window.resize(1100, 500)
    page = pages.pages[pages.current_page]
    assert (
        pages.mapFromScene(page.sceneBoundingRect()).boundingRect().height()
        <= pages.viewport().height()
    )
    handle = window.splitter.handle(1)
    start = handle.rect().center()
    qtbot.mousePress(handle, Qt.MouseButton.LeftButton, pos=start)
    qtbot.mouseMove(handle, pos=start - QPoint(window.thumbnails.width() + 10, 0))
    qtbot.mouseRelease(handle, Qt.MouseButton.LeftButton)
    assert window.splitter.sizes()[0] == 0
    assert not window.actions["thumbnails"].isChecked()
    pages.zoom_by(1.4)
    pages.go_to(8)
    zoom = pages.zoom
    top = pages.mapToScene(QPoint()).y()
    window.actions["thumbnails"].trigger()
    assert pages.zoom == zoom
    assert abs(pages.mapToScene(QPoint()).y() - top) <= 1 / zoom
    width = window.thumbnails.width()
    window.actions["thumbnails"].trigger()
    window.close()
    restored = MainWindow(Settings.load())
    qtbot.addWidget(restored)
    restored.show()
    assert restored.splitter.sizes()[0] == 0
    restored.actions["thumbnails"].trigger()
    assert restored.thumbnails.width() == width


def test_thumbnail_size_controls(
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    window = open_window(qtbot, pdf_factory, monkeypatch, tmp_path)
    view = window.thumbnails.view
    assert view.iconSize().width() == 200
    window.actions["larger_thumbnails"].trigger()
    assert view.iconSize().width() > 200
    pos = view.viewport().rect().center()
    wheel = QWheelEvent(
        QPointF(pos),
        QPointF(view.viewport().mapToGlobal(pos)),
        QPoint(),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.ControlModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,  # noqa: FBT003  # PY-DEF-3: Qt receives the wheel inversion flag positionally.
    )
    QApplication.sendEvent(view.viewport(), wheel)
    assert view.iconSize().width() == 200
    window.actions["smaller_thumbnails"].trigger()
    assert view.iconSize().width() < 200
    model = window.thumbnails.model
    qtbot.waitUntil(lambda: 0 in model.pixmaps)
    assert (
        abs(
            model.pixmaps[0].height()
            - view.iconSize().width() * view.viewport().devicePixelRatioF()
        )
        <= 1
    )
    assert model.current_row == window.pages.current_page
    assert model.index(0).data() == "1"
    window.close()
    settings = Settings.load()
    assert settings.thumbnail_size == view.iconSize().width()


def test_thumbnail_settings(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    assert Settings.load(path).thumbnail_size == 200
    for raw, expected in [("true", 200), ("99", 100), ("999", 400)]:
        path.write_text('{"thumbnail_size": ' + raw + "}")
        assert Settings.load(path).thumbnail_size == expected
    Settings(thumbnail_size=250, thumbnails_visible=False, thumbnail_width=280).save(
        path
    )
    loaded = Settings.load(path)
    assert (
        loaded.thumbnail_size,
        loaded.thumbnails_visible,
        loaded.thumbnail_width,
    ) == (250, False, 280)


def test_current_page_highlight_keeps_thumbnail_selection(
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    window = open_window(qtbot, pdf_factory, monkeypatch, tmp_path)
    panel = window.thumbnails
    viewport = panel.view.viewport()
    for row, modifiers in (
        (0, Qt.KeyboardModifier.NoModifier),
        (1, Qt.KeyboardModifier.ControlModifier),
    ):
        pos = panel.view.visualRect(panel.model.index(row)).center()
        qtbot.mouseClick(viewport, Qt.MouseButton.LeftButton, modifiers, pos=pos)
    assert window.pages.current_page == 1
    panel.select_page(2)
    assert panel.model.current_row == 2
    assert {index.row() for index in panel.view.selectedIndexes()} == {0, 1}
