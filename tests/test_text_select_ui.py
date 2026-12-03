from pathlib import Path
from unittest.mock import patch

import pytest
from copy_helpers import (
    CTRL,
    KEY,
    LEFT,
    clipboard_png,
    discard_dialog,
    drag,
    open_window,
    point,
    sample,
)
from copy_sample import CYRILLIC, SAMPLE_TEXT
from form_factory import build_form_pdf
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot

from pdf_signer.core import document
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.pagetext import read_page_text
from pdf_signer.core.undo import AddItem
from pdf_signer.i18n import set_language, tr, translator
from pdf_signer.ui.copy_actions import build_context_menu
from pdf_signer.ui.main_window import MainWindow
from pdf_signer.ui.text_selection import Caret


@pytest.mark.parametrize(("rotation", "zoom"), [(0, 1.0), (90, 2.5)])
def test_drag_lines_copies_plain_text(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, rotation: int, zoom: float
) -> None:
    window = open_window(qtbot, sample(tmp_path / "text.pdf", rotation=rotation), zoom)
    view = window.pages
    copy = window.actions["copy"]
    clipboard = qapp.clipboard()
    clipboard.setText("sentinel")
    assert not copy.isEnabled()
    qtbot.keyClick(view.viewport(), KEY.Key_C, CTRL)
    assert clipboard.text() == "sentinel"
    drag(qtbot, window, point(window, 29, 47), point(window, 100, 72))
    assert copy.isEnabled()
    copy.trigger()
    assert clipboard.text() == SAMPLE_TEXT
    mime = clipboard.mimeData()
    assert mime is not None
    assert mime.formats() == ["text/plain"]
    clipboard.setText("sentinel")
    qtbot.keyClick(view.viewport(), KEY.Key_C, CTRL)
    assert clipboard.text() == SAMPLE_TEXT
    qtbot.keyClick(view.viewport(), KEY.Key_Escape)
    assert not copy.isEnabled()


def test_double_click_palette_and_clear(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    window = open_window(qtbot, sample(tmp_path / "word.pdf"), 2.5)
    view = window.pages
    viewport = view.viewport()
    qtbot.mouseDClick(viewport, LEFT, pos=point(window, 46, 72))
    selection = window.editing.selection
    assert selection.selected_text() == "Привет"
    assert selection.layers[0].rects
    before = view.grab().toImage()
    palette = QPalette(view.palette())
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#fa1515"))
    view.setPalette(palette)
    after = view.grab().toImage()
    hit = point(window, 46, 72) + viewport.pos()
    assert before.pixel(hit) != after.pixel(hit)
    menu = build_context_menu(window)
    assert menu.actions() == [window.actions["copy"], window.actions["tool.area"]]
    menu.actions()[0].trigger()
    assert qapp.clipboard().text() == "Привет"
    qtbot.mouseClick(viewport, LEFT, pos=point(window, 100, 130))
    assert not selection.layers
    assert not menu.actions()[0].isEnabled()


def test_two_presses_reuse_page_text(qtbot: QtBot, tmp_path: Path) -> None:
    window = open_window(qtbot, sample(tmp_path / "cached.pdf"), 1)
    viewport = window.pages.viewport()
    selection = window.editing.selection
    viewport_pos = point(window, 46, 47)
    with patch.object(document, "read_page_text", wraps=read_page_text) as read:
        for _ in range(2):
            qtbot.mousePress(viewport, LEFT, pos=viewport_pos)
            assert selection.anchor is not None
            qtbot.mouseRelease(viewport, LEFT, pos=viewport_pos)
        read.assert_called_once()


def test_across_pages(qtbot: QtBot, tmp_path: Path) -> None:
    window = open_window(qtbot, sample(tmp_path / "pages.pdf", pages=2), 1)
    drag(qtbot, window, point(window, 29, 47), point(window, 100, 72, index=1))
    assert window.editing.selection.selected_text() == f"{SAMPLE_TEXT}\n{SAMPLE_TEXT}"


def test_page_span_and_cache_limits(qtbot: QtBot, tmp_path: Path) -> None:
    window = open_window(qtbot, sample(tmp_path / "span.pdf", pages=12), 0.25)
    drag(qtbot, window, point(window, 29, 47), point(window, 100, 72, index=11))
    selection = window.editing.selection
    assert selection.anchor == Caret(0, 0)
    assert selection.focus == Caret(9, len(SAMPLE_TEXT))
    assert selection.selected_text() == "\n".join([SAMPLE_TEXT] * 10)
    assert len(selection.cache) == 8
    assert window.statusBar().currentMessage() == tr("select.span_limit", pages=10)


def test_link_click_follows_but_drag_selects(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = open_window(qtbot, sample(tmp_path / "link.pdf", pages=2, linked=True), 1)
    view = window.pages
    targets: list[int] = []
    monkeypatch.setattr(view, "go_to", targets.append)
    start = point(window, 29, 47)
    qtbot.mouseClick(view.viewport(), LEFT, pos=start)
    assert targets == [1]
    drag(qtbot, window, start, point(window, 96, 47))
    assert targets == [1]
    assert window.editing.selection.selected_text() == "Latin word!"


@pytest.mark.parametrize("kind", [Kind.CHECK, Kind.TEXT])
def test_overlay_drag_has_priority(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: Kind
) -> None:
    monkeypatch.setattr(QMessageBox, "question", discard_dialog)
    window = open_window(qtbot, sample(tmp_path / "drag.pdf"), 2.5)
    overlay = window.pages.editing_overlay
    item = OverlayItem(
        1, kind, 0, (25, 34, 82, 57), text="Overlay" if kind == Kind.TEXT else ""
    )
    window.undo_stack.push(AddItem(overlay.model, item))
    drag(qtbot, window, point(window, 46, 47), point(window, 67, 67))
    assert overlay.graphics[item.id].item.rect != item.rect
    assert window.editing.selection.anchor is None


def test_form_field_has_priority(qtbot: QtBot, tmp_path: Path) -> None:
    path = tmp_path / "form.pdf"
    build_form_pdf(path)
    window = open_window(qtbot, path, 1)
    view = window.pages
    window.editing.selection.set_range(Caret(0, 0), Caret(0, 1))
    forms = window.editing.forms
    mark = forms.highlights[0][0]
    qtbot.mouseClick(
        view.viewport(), LEFT, pos=view.mapFromScene(mark.sceneBoundingRect().center())
    )
    assert forms.editor is not None
    assert window.editing.selection.anchor is None


def test_whiteout_masks_copy_and_highlights_until_undo(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    window = open_window(qtbot, sample(tmp_path / "mask.pdf"), 2.5)
    overlay = window.pages.editing_overlay
    item = OverlayItem(1, Kind.WHITEOUT, 0, (22, 33, 100, 56))
    window.undo_stack.push(AddItem(overlay.model, item))
    selection = window.editing.selection
    selection.set_range(Caret(0, 0), Caret(0, 11))
    qapp.clipboard().setText("sentinel")
    window.actions["copy"].trigger()
    assert qapp.clipboard().text() == "sentinel"
    assert not selection.layers
    selection.set_range(Caret(0, 0), Caret(0, 22))
    window.actions["copy"].trigger()
    assert qapp.clipboard().text() == CYRILLIC
    assert len(selection.layers[0].rects) == 1
    window.actions["undo"].trigger()
    window.actions["copy"].trigger()
    assert qapp.clipboard().text() == SAMPLE_TEXT
    assert len(selection.layers[0].rects) == 2


@pytest.mark.parametrize(
    ("language", "label"), [("en", "Select area"), ("ru", "Выделить область")]
)
def test_scan_hint_and_area(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    request: pytest.FixtureRequest,
    language: str,
    label: str,
) -> None:
    previous = translator.language
    request.addfinalizer(lambda: set_language(previous))
    set_language(language)
    window = open_window(
        qtbot, sample(tmp_path / "scan.pdf", scan=True), 1, language=language
    )
    assert window.actions["tool.area"].text() == label
    start, end = point(window, 20, 25), point(window, 70, 95)
    drag(qtbot, window, start, end)
    assert not window.actions["copy"].isEnabled()
    hint = window.statusBar().currentMessage()
    assert tr("tool.area") in hint
    assert hint == tr("select.no_text")
    window.actions["tool.area"].trigger()
    drag(qtbot, window, start, end)
    assert clipboard_png(qapp).pixelColor(20, 20).lightness() < 10


def test_search_input_owns_its_copy_shortcut(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    window = open_window(qtbot, sample(tmp_path / "search.pdf"), 1)
    window.editing.selection.set_range(Caret(0, 0), Caret(0, 5))
    window.search_bar.activate()
    field = window.search_bar.input
    field.setText("Search query")
    field.selectAll()
    qtbot.keyClick(field, KEY.Key_C, CTRL)
    assert qapp.clipboard().text() == "Search query"


def test_copy_shortcuts_do_not_overlap(qtbot: QtBot, tmp_path: Path) -> None:
    window: MainWindow = open_window(qtbot, sample(tmp_path / "keys.pdf"), 1)
    for name in ("copy", "tool.area"):
        bindings = window.actions[name].shortcuts()
        assert bindings
        assert all(
            binding not in action.shortcuts()
            for key, action in window.actions.items()
            if key != name
            for binding in bindings
        )
