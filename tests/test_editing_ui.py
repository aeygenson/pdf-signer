from datetime import date

import pymupdf
import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QTimer, QUrl
from PySide6.QtGui import QDropEvent, QInputMethodEvent
from PySide6.QtWidgets import QFileDialog, QMenu, QMessageBox

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.overlay import Kind
from pdf_signer.core.save import SaveError
from pdf_signer.i18n import tr
from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow
from pdf_signer.ui.settings_dialog import SettingsDialog

Left = Qt.MouseButton.LeftButton
Ctrl = Qt.KeyboardModifier.ControlModifier
Shift = Qt.KeyboardModifier.ShiftModifier
Button = QMessageBox.StandardButton


@pytest.fixture
def editing_window(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(QMessageBox, "question", lambda *args: Button.Discard)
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


def page_point(view, row, x, y):
    return view.mapFromScene(view.pages[row].mapToScene(QPointF(x, y)))


@pytest.mark.parametrize(("row", "zoom"), [(0, 1), (1, 2.5)])
def test_place_all_tools_and_edit_text(editing_window, qtbot, row, zoom, qapp):
    window = editing_window
    view = window.pages
    overlay = view.overlay
    assert set(window.editing.tools.actions) == {Kind.TEXT, Kind.DATE, Kind.CHECK, Kind.CROSS, Kind.WHITEOUT}
    window.toggle_thumbnails(False)
    view.zoom_by(zoom / view.zoom)
    view.go_to(row)
    for kind, x, y in ((Kind.TEXT, 70, 80), (Kind.DATE, 70, 130), (Kind.CHECK, 90, 180),
                       (Kind.CROSS, 120, 180), (Kind.WHITEOUT, 70, 225)):
        window.editing.tools.actions[kind].trigger()
        position = page_point(view, row, x, y)
        if kind is Kind.WHITEOUT:
            qtbot.mousePress(view.viewport(), Left, pos=position)
            qtbot.mouseRelease(view.viewport(), Left, pos=page_point(view, row, x + 50, y + 24))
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
        assert item.kind == kind and item.page == row and item.turn == window.document.rotation(row)
        assert overlay.graphics[item.id].parentItem() is view.pages[row]
        model_before_undo = overlay.model.items()
        qtbot.keyClick(view.viewport(), Qt.Key.Key_Z, modifier=Ctrl)
        assert item not in overlay.model.items()
        qtbot.keyClick(view.viewport(), Qt.Key.Key_Z, modifier=Ctrl | Shift)
        assert overlay.model.items() == model_before_undo
    text, day, *_ = overlay.model.items()
    assert text.text == "Hello\nПривет"
    assert day.text == date.today().isoformat()
    center = view.mapFromScene(overlay.graphics[text.id].mapToScene(overlay.graphics[text.id].box.center()))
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
    target = window.document.path.with_stem(f"edited-{row}")
    assert window.editing.saving.write(target, overwrite=False)
    with pymupdf.open(target) as pdf:
        assert {"Edited", day.text} <= {word[4] for word in pdf[row].get_text("words")}
        assert len(pdf[row].get_drawings()) >= 4


def test_move_resize_style_and_delete(editing_window, qtbot):
    window = editing_window
    view = window.pages
    overlay = view.overlay
    window.editing.tools.actions[Kind.DATE].trigger()
    qtbot.mouseClick(view.viewport(), Left, pos=page_point(view, 0, 80, 140))
    old, = overlay.model.items()
    graphic = overlay.graphics[old.id]

    def drag(origin, delta):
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
            assert handle.deviceTransform(view.viewportTransform()).mapRect(handle.rect()).width() == 8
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


def test_page_menu_context_and_thumbnail_selection(editing_window, qtbot, monkeypatch, qapp):
    window = editing_window
    view = window.thumbnails.view
    model = view.model()
    for row, modifier in ((0, Qt.KeyboardModifier.NoModifier), (1, Ctrl)):
        qtbot.mouseClick(view.viewport(), Left, modifier, view.visualRect(model.index(row)).center())
    assert sorted(index.row() for index in view.selectionModel().selectedRows()) == [0, 1]
    observed = []
    def context():
        menu = qapp.activePopupWidget()
        assert isinstance(menu, QMenu)
        observed.extend(menu.actions())
        menu.close()
        menu.actions()[0].trigger()
    QTimer.singleShot(0, context)
    view.customContextMenuRequested.emit(view.visualRect(model.index(1)).center())
    assert observed == [window.actions[key] for key in ("page.left", "page.right", "page.delete")]
    assert [window.document.rotation(i) for i in (0, 1)] == [270, 0]
    window.actions["undo"].trigger()
    assert [window.document.rotation(i) for i in (0, 1)] == [0, 90]
    window.pages.go_to(3)
    assert [row.row() for row in view.selectionModel().selectedRows()] == [3]
    view.selectAll()
    errors = []
    monkeypatch.setattr(window, "_open_error", errors.append)
    window.actions["page.delete"].trigger()
    assert errors == ["page.keep_one"] and window.document.page_count == 4


def test_save_as_and_prompts(editing_window, qtbot, monkeypatch, tmp_path):
    window = editing_window
    original = window.document.path
    before = original.read_bytes()
    target = tmp_path / "result.pdf"
    assert not window.actions["save"].isEnabled()
    window.editing.tools.actions[Kind.CHECK].trigger()
    qtbot.mouseClick(window.pages.viewport(), Left, pos=page_point(window.pages, 0, 100, 100))
    assert window.actions["save"].isEnabled() and "*" in window.windowTitle()
    answers = iter([Button.Cancel, Button.Cancel, Button.Cancel])
    monkeypatch.setattr(QMessageBox, "question", lambda *args: next(answers))
    assert not window.close()
    assert not window.open_pdf(tmp_path / "another.pdf")
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(tmp_path / "another.pdf"))])
    event = QDropEvent(QPointF(10, 10), Qt.DropAction.CopyAction, mime, Left,
                       Qt.KeyboardModifier.NoModifier)
    window.dropEvent(event)
    assert window.document.path == original and not window.undo_stack.isClean()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **kw: (str(target), ""))
    window.actions["save.as"].trigger()
    assert window.document.path == target and window.undo_stack.isClean()
    assert original.read_bytes() == before
    with pymupdf.open(target) as pdf:
        assert pdf[0].get_drawings()
    assert "*" not in window.windowTitle() and not window.actions["save"].isEnabled()


def test_custom_date_setting_with_preview(editing_window, qtbot):
    dialog = SettingsDialog(editing_window.settings, editing_window)
    qtbot.addWidget(dialog)
    date_ui = dialog.date_settings
    date_ui.formats.setCurrentIndex(date_ui.formats.findData("custom"))
    date_ui.pattern.setText("bad")
    assert date_ui.preview.text() == tr("date.invalid")
    assert editing_window.settings.date_format == "iso"
    date_ui.pattern.setText("ДД/ММ/ГГ")
    assert editing_window.settings.date_format == "custom:ДД/ММ/ГГ"
    assert date.today().strftime("%d/%m/%y") in date_ui.preview.text()


def test_page_delete_confirms_items_and_undo_restores_them(editing_window, qtbot, monkeypatch):
    window = editing_window
    view = window.pages
    window.editing.tools.actions[Kind.CROSS].trigger()
    qtbot.mouseClick(view.viewport(), Left, pos=page_point(view, 0, 100, 120))
    item, = view.overlay.model.items()
    prompts = []
    replies = iter([Button.No, Button.Yes])
    with monkeypatch.context() as patch:
        def question(parent, title, message, buttons, default):
            prompts.append(message)
            assert default == Button.No
            return next(replies)
        patch.setattr(QMessageBox, "question", question)
        window.actions["page.delete"].trigger()
        assert window.document.order == (0, 1, 2, 3)
        window.actions["page.delete"].trigger()
        assert window.document.order == (1, 2, 3)
    assert prompts == [tr("page.delete_with_items", pages=1, items=1)] * 2
    assert item.id not in view.overlay.graphics
    window.actions["undo"].trigger()
    assert window.document.order == (0, 1, 2, 3)
    assert view.overlay.graphics[item.id].item == item
    window.actions["redo"].trigger()
    assert window.document.order == (1, 2, 3)


def test_save_failure_leaves_edits_and_existing_target(editing_window, qtbot, monkeypatch, tmp_path):
    window = editing_window
    view = window.pages
    window.editing.tools.actions[Kind.CHECK].trigger()
    qtbot.mouseClick(view.viewport(), Left, pos=page_point(view, 0, 100, 120))
    document = window.document
    item, = view.overlay.model.items()
    target = tmp_path / "existing.pdf"
    target.write_bytes(b"existing")
    before = set(tmp_path.iterdir())
    errors = []
    monkeypatch.setattr(window, "_open_error", errors.append)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **kw: (str(target), ""))
    with monkeypatch.context() as patch:
        def fail(*args, **kwargs):
            raise SaveError("save.failed")
        patch.setattr("pdf_signer.ui.save_actions.bake", fail)
        assert not window.editing.saving.save_as()
    assert errors == ["save.failed"] and set(tmp_path.iterdir()) == before
    assert target.read_bytes() == b"existing"
    assert view.overlay.model.get(item.id) == item and window.document is document
    assert not window.undo_stack.isClean()
    assert window.editing.saving.save_as()
    assert window.undo_stack.isClean() and window.document.path == target


def test_save_without_source_uses_save_as(editing_window, tmp_path, monkeypatch):
    window = editing_window
    pdf = pymupdf.open()
    pdf.new_page()
    document = PdfDocument(pdf)
    document.suggested_path = tmp_path / "converted.pdf"
    window.set_document(document)
    requested = []
    def choose(parent, title, initial, filters, **options):
        requested.append(initial)
        return initial, ""
    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
    assert window.actions["save"].isEnabled()
    assert window.editing.saving.save()
    assert requested == [str(document.suggested_path)]
    assert window.document.path == document.suggested_path
