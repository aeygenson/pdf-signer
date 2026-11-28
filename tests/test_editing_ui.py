from datetime import date
from pathlib import Path

import pymupdf
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QInputMethodEvent
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QWidget
from pytestqt.qtbot import QtBot

from pdf_signer.core.overlay import Kind
from pdf_signer.i18n import tr
from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow
from pdf_signer.ui.page_view import PageView
from pdf_signer.ui.settings_dialog import SettingsDialog

Left = Qt.MouseButton.LeftButton
Ctrl = Qt.KeyboardModifier.ControlModifier
Shift = Qt.KeyboardModifier.ShiftModifier
Button = QMessageBox.StandardButton


@pytest.fixture
def editing_window(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> MainWindow:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(QMessageBox, "question", lambda *_args: Button.Discard)
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    path = tmp_path / "input.pdf"
    with pymupdf.open() as pdf:
        for angle in (0, 90, 0, 0):
            page = pdf.new_page(width=400, height=560)
            page.insert_text((50, 50), f"page {page.number}")
            page.set_rotation(angle)
        pdf.save(path)
    window.resize(1300, 850)
    window.show()
    assert window.open_pdf(path)
    return window


def page_point(view: PageView, row: int, x: float, y: float) -> QPoint:
    return view.mapFromScene(view.pages[row].mapToScene(QPointF(x, y)))


@pytest.mark.parametrize(("row", "zoom"), [(0, 1), (1, 2.5)])
def test_place_all_tools_and_edit_text(  # noqa: PLR0915  # PY-DEF-2: Keep this existing integration scenario and its ordered assertions together.
    editing_window: MainWindow, qtbot: QtBot, row: int, zoom: float, qapp: QApplication
) -> None:
    window = editing_window
    view = window.pages
    overlay = view.editing_overlay
    assert set(window.editing.tools.actions) == {
        Kind.TEXT,
        Kind.DATE,
        Kind.CHECK,
        Kind.CROSS,
        Kind.WHITEOUT,
    }
    window.toggle_thumbnails(enabled=False)
    view.zoom_by(zoom / view.zoom)
    view.go_to(row)
    for kind, x, y in (
        (Kind.TEXT, 70, 80),
        (Kind.DATE, 70, 130),
        (Kind.CHECK, 90, 180),
        (Kind.CROSS, 120, 180),
        (Kind.WHITEOUT, 70, 225),
    ):
        window.editing.tools.actions[kind].trigger()
        position = page_point(view, row, x, y)
        if kind is Kind.WHITEOUT:
            qtbot.mousePress(view.viewport(), Left, pos=position)
            qtbot.mouseRelease(
                view.viewport(), Left, pos=page_point(view, row, x + 50, y + 24)
            )
        else:
            qtbot.mouseClick(view.viewport(), Left, pos=position)
        if kind is Kind.TEXT:
            assert overlay.editor is not None
            qtbot.keyClicks(view.viewport(), "Hello")
            qtbot.keyClick(view.viewport(), Qt.Key.Key_Return)
            event = QInputMethodEvent()
            event.setCommitString("Привет")
            qapp.sendEvent(view, event)
            qtbot.keyClick(view.viewport(), Qt.Key.Key_Return, modifier=Ctrl)
            assert overlay.editor is None
        item = overlay.model.items()[-1]
        assert item.kind == kind
        assert item.page == row
        assert window.document is not None
        assert item.turn == window.document.rotation(row)
        assert overlay.graphics[item.id].parentItem() is view.pages[row]
        model_before_undo = overlay.model.items()
        qtbot.keyClick(view.viewport(), Qt.Key.Key_Z, modifier=Ctrl)
        assert item not in overlay.model.items()
        qtbot.keyClick(view.viewport(), Qt.Key.Key_Z, modifier=Ctrl | Shift)
        assert overlay.model.items() == model_before_undo
    text, day, *_ = overlay.model.items()
    assert text.text == "Hello\nПривет"  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
    assert day.text == date.today().isoformat()
    center = view.mapFromScene(
        overlay.graphics[text.id].mapToScene(overlay.graphics[text.id].box.center())
    )
    qtbot.mouseDClick(view.viewport(), Left, pos=center)
    assert overlay.editor is not None
    qtbot.keyClick(view.viewport(), Qt.Key.Key_A, modifier=Ctrl)
    qtbot.keyClicks(view.viewport(), "Changed")
    qtbot.keyClick(view.viewport(), Qt.Key.Key_Z, modifier=Ctrl)
    assert overlay.editor.toPlainText() == text.text
    qtbot.keyClick(view.viewport(), Qt.Key.Key_Z, modifier=Ctrl | Shift)
    assert overlay.editor.toPlainText() == "Changed"
    qtbot.keyClick(view.viewport(), Qt.Key.Key_A, modifier=Ctrl)
    qtbot.keyClicks(view.viewport(), "Edited")
    qtbot.keyClick(view.viewport(), Qt.Key.Key_Return, modifier=Ctrl)
    assert overlay.model.get(text.id).text == "Edited"
    window.actions["undo"].trigger()
    assert overlay.model.get(text.id) == text
    window.actions["redo"].trigger()
    assert overlay.model.get(text.id).text == "Edited"
    assert window.document is not None
    assert window.document.path is not None
    target = window.document.path.with_stem(f"edited-{row}")
    assert window.editing.saving.write(target, overwrite=False)
    with pymupdf.open(target) as pdf:
        assert {"Edited", day.text} <= {word[4] for word in pdf[row].get_text("words")}
        assert len(pdf[row].get_drawings()) >= 4


def test_move_resize_style_and_delete(editing_window: MainWindow, qtbot: QtBot) -> None:
    window = editing_window
    view = window.pages
    overlay = view.editing_overlay
    window.editing.tools.actions[Kind.DATE].trigger()
    qtbot.mouseClick(view.viewport(), Left, pos=page_point(view, 0, 80, 140))
    (old,) = overlay.model.items()
    graphic = overlay.graphics[old.id]

    def drag(origin: QPointF, delta: QPoint) -> None:
        scene = view.mapFromScene(graphic.mapToScene(origin))
        qtbot.mousePress(view.viewport(), Left, pos=scene)
        qtbot.mouseMove(view.viewport(), scene + delta)
        qtbot.mouseRelease(view.viewport(), Left, pos=scene + delta)

    drag(graphic.box.center(), QPoint(40, 32))
    moved = overlay.model.get(old.id)
    assert moved.rect != old.rect
    window.actions["undo"].trigger()
    assert overlay.model.get(old.id) == old
    window.actions["redo"].trigger()
    assert overlay.model.get(old.id) == moved
    drag(graphic.box.bottomRight(), QPoint(28, 24))
    resized = overlay.model.get(old.id)
    assert resized.size > moved.size
    window.actions["undo"].trigger()
    assert overlay.model.get(old.id) == moved
    window.actions["redo"].trigger()
    assert overlay.model.get(old.id) == resized
    for zoom in (0.5, 4):
        view.zoom_by(zoom / view.zoom)
        for handle in graphic.handles:
            assert (
                handle.deviceTransform(view.viewportTransform())
                .mapRect(handle.rect())
                .width()
                == 8
            )
    tools = window.editing.tools
    tools.size.setValue(18)
    assert overlay.model.get(old.id).size == 18
    tools.color.setCurrentIndex(tools.color.findData("blue"))
    styled = overlay.model.get(old.id)
    assert styled.color == "blue"
    window.actions["undo"].trigger()
    assert overlay.model.get(old.id).color == "black"
    window.actions["redo"].trigger()
    assert overlay.model.get(old.id) == styled
    qtbot.keyClick(view.viewport(), Qt.Key.Key_Delete)
    assert not overlay.model.items()
    window.actions["undo"].trigger()
    assert overlay.model.get(old.id) == styled
    window.actions["redo"].trigger()
    assert not overlay.model.items()


def test_page_menu_context_and_thumbnail_selection(
    editing_window: MainWindow,
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    window = editing_window
    view = window.thumbnails.view
    model = window.thumbnails.model
    for row, modifier in ((0, Qt.KeyboardModifier.NoModifier), (1, Ctrl)):
        qtbot.mouseClick(
            view.viewport(), Left, modifier, view.visualRect(model.index(row)).center()
        )
    assert sorted(index.row() for index in view.selectionModel().selectedRows()) == [
        0,
        1,
    ]
    observed = []

    def context() -> None:
        menu = qapp.activePopupWidget()
        assert isinstance(menu, QMenu)
        observed.extend(menu.actions())
        menu.close()
        menu.actions()[0].trigger()

    QTimer.singleShot(0, context)
    view.customContextMenuRequested.emit(view.visualRect(model.index(1)).center())
    assert observed == [
        window.actions[key] for key in ("page.left", "page.right", "page.delete")
    ]
    assert window.document is not None
    assert [window.document.rotation(i) for i in (0, 1)] == [270, 0]
    window.actions["undo"].trigger()
    assert [window.document.rotation(i) for i in (0, 1)] == [0, 90]
    window.pages.go_to(3)
    assert [row.row() for row in view.selectionModel().selectedRows()] == [3]
    view.selectAll()
    errors: list[str] = []
    monkeypatch.setattr(window, "_open_error", errors.append)
    window.actions["page.delete"].trigger()
    assert errors == ["page.keep_one"]
    assert window.document.page_count == 4


def test_custom_date_setting_with_preview(
    editing_window: MainWindow, qtbot: QtBot
) -> None:
    dialog = SettingsDialog(editing_window.settings, editing_window)
    qtbot.addWidget(dialog)
    date_ui = dialog.date_settings
    date_ui.formats.setCurrentIndex(date_ui.formats.findData("custom"))
    date_ui.pattern.setText("bad")
    assert date_ui.preview.text() == tr("date.invalid")
    assert editing_window.settings.date_format == "iso"
    date_ui.pattern.setText("ДД/ММ/ГГ")  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
    assert editing_window.settings.date_format == "custom:ДД/ММ/ГГ"  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
    assert date.today().strftime("%d/%m/%y") in date_ui.preview.text()


def test_page_delete_confirms_items_and_undo_restores_them(
    editing_window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = editing_window
    view = window.pages
    window.editing.tools.actions[Kind.CROSS].trigger()
    qtbot.mouseClick(view.viewport(), Left, pos=page_point(view, 0, 100, 120))
    (item,) = view.editing_overlay.model.items()
    prompts = []
    replies = iter([Button.No, Button.Yes])
    with monkeypatch.context() as patch:

        def question(
            _parent: QWidget,
            _title: str,
            message: str,
            _buttons: Button,
            default: Button,
        ) -> Button:
            prompts.append(message)
            assert default == Button.No
            return next(replies)

        patch.setattr(QMessageBox, "question", question)
        window.actions["page.delete"].trigger()
        assert window.document is not None
        assert window.document.order == (0, 1, 2, 3)
        window.actions["page.delete"].trigger()
        assert window.document.order == (1, 2, 3)
    assert prompts == [tr("page.delete_with_items", pages=1, items=1)] * 2
    assert item.id not in view.editing_overlay.graphics
    window.actions["undo"].trigger()
    assert window.document.order == (0, 1, 2, 3)
    assert view.editing_overlay.graphics[item.id].item == item
    window.actions["redo"].trigger()
    assert window.document.order == (1, 2, 3)
