from pathlib import Path
from typing import cast

import pymupdf
import pytest
from conftest import PdfFactory
from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLabel, QWidgetAction
from pytestqt.qtbot import QtBot

from pdf_signer.core.overlay import Kind
from pdf_signer.i18n import set_language, tr
from pdf_signer.library.hand_fonts import FONTS, fonts_for
from pdf_signer.library.model import INITIALS, SIGNATURE, LibraryItem
from pdf_signer.settings import Settings
from pdf_signer.themes import apply_theme
from pdf_signer.ui.library_dialog import LibraryDialog
from pdf_signer.ui.main_window import MainWindow
from pdf_signer.ui.overlay_geometry import frame_box, resize
from pdf_signer.ui.signature_menu import SignatureRow
from pdf_signer.ui.signature_paint import THUMB_ROLE
from pdf_signer.ui.typed_dialog import TypedDialog


@pytest.fixture
def signing_window(
    qtbot: QtBot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    pdf_factory: PdfFactory,
) -> MainWindow:
    for name in ("HOME", "XDG_DATA_HOME", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(name, str(tmp_path))
    window = MainWindow(Settings(language="en"))
    monkeypatch.setattr(window.editing.saving, "confirm_discard", lambda: True)
    qtbot.addWidget(window)
    window.resize(1330, 900)
    window.show()
    assert not window.editing.signature_menu.button.isEnabled()
    assert window.open_pdf(pdf_factory(count=2))
    return window


def _create(
    window: MainWindow,
    qtbot: QtBot,
    text: str,
    person_index: int = 0,
    *,
    initials: bool = False,
) -> LibraryItem:
    library = window.editing.library
    typed = TypedDialog(library, library.people()[person_index].id, window)
    qtbot.addWidget(typed)
    typed.show()
    typed.name.setText(text)
    typed.initials.setChecked(initials)
    qtbot.waitUntil(lambda: not typed._timer.isActive(), timeout=4000)
    assert typed.fonts.count() == len(fonts_for(text))
    thumb = typed.fonts.item(0).data(THUMB_ROLE).toImage()
    assert any(
        thumb.pixelColor(x, y).blue() - thumb.pixelColor(x, y).red() > 15
        for x in range(4, thumb.width() - 4)
        for y in range(4, thumb.height() - 4)
    )
    qtbot.mouseClick(
        typed.buttons.button(QDialogButtonBox.StandardButton.Ok),
        Qt.MouseButton.LeftButton,
    )
    item = library.items()[-1]
    assert item.kind == (INITIALS if initials else SIGNATURE)
    assert item.person == library.people()[person_index].id
    assert item.label == text
    return item


def test_typed_signature_through_toolbar_and_save(
    signing_window: MainWindow, qtbot: QtBot, tmp_path: Path
) -> None:
    window = signing_window
    menu = window.editing.signature_menu
    library = window.editing.library
    sig = _create(window, qtbot, "Alex Eygenson")
    initials = _create(window, qtbot, "А.Э.", 1, initials=True)  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
    assert [item.hotkey for item in (sig, initials)] == ["1", "4"]
    assert menu.button.isEnabled()
    menu.menu.popup(menu.button.mapToGlobal(menu.button.rect().bottomLeft()))
    qtbot.waitUntil(menu.menu.isVisible)
    assert (
        len(
            [
                action
                for action in menu.menu.actions()
                if isinstance(action, QWidgetAction)
            ]
        )
        == 2
    )
    first_entry = next(
        action for action in menu.menu.actions() if isinstance(action, QWidgetAction)
    )
    assert first_entry.defaultWidget().isVisible()
    qtbot.mouseClick(first_entry.defaultWidget(), Qt.MouseButton.LeftButton)
    assert window.editing.tools.signature_id == sig.id
    view = window.pages
    for row, item, zoom in ((0, sig, 1), (1, initials, 2.5)):
        view.zoom_by(zoom / view.zoom)
        view.go_to(row)
        if row:
            qtbot.keyClick(view, Qt.Key.Key_4, Qt.KeyboardModifier.ControlModifier)
            assert window.editing.tools.signature_id is None
            qtbot.keyClick(view, Qt.Key.Key_4)
        assert window.editing.tools.signature_id == item.id
        point = view.mapFromScene(view.pages[row].mapToScene(QPointF(160, 125)))
        assert view.viewport().rect().contains(point)
        qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=point)
        placed = view.editing_overlay.model.items()[-1]
        assert (placed.kind, placed.page, placed.turn, placed.image) == (
            Kind.SIGNATURE,
            row,
            row * 90,
            item.id,
        )
        assert window.document is not None
        geometry = window.document.geometry(row)
        x0, y0, x1, y1 = geometry.rect_to_display(placed.rect)
        assert ((x0 + x1) / 2, (y0 + y1) / 2) == pytest.approx((160, 125), abs=1)
        assert (x1 - x0) / (y1 - y0) == pytest.approx(item.width / item.height)
        assert window.editing.tools.signature_id is None
    library.delete_item(initials.id)
    qtbot.keyClick(view, Qt.Key.Key_Delete)
    assert len(view.editing_overlay.model.items()) == 1
    window.undo_stack.undo()
    assert len(view.editing_overlay.model.items()) == 2
    target = tmp_path / "signed.pdf"
    assert window.editing.saving.write(target, overwrite=False)
    with pymupdf.open(target) as pdf:
        assert all(
            len(page.get_images()) == 1 and page.get_images()[0][1] for page in pdf
        )


def test_dialog_filtering_and_manage_retranslate(
    signing_window: MainWindow, qtbot: QtBot
) -> None:
    library = signing_window.editing.library
    person = library.people()[0]
    typed = TypedDialog(library, person.id)
    qtbot.addWidget(typed)
    assert typed.fonts.count() == len(FONTS)
    typed.name.setText("日本")
    qtbot.waitUntil(lambda: typed.fonts.count() == 0)
    assert not typed.buttons.button(QDialogButtonBox.StandardButton.Ok).isEnabled()
    _create(signing_window, qtbot, "Test")
    manage = LibraryDialog(library)
    qtbot.addWidget(manage)
    assert manage.items.count() == 1
    (item,) = library.items()
    manage.hotkey.setCurrentIndex(5)
    manage.hotkey.activated.emit(5)
    assert library.get(item.id).hotkey == "5"
    manage.owner.setCurrentIndex(1)
    manage.owner.activated.emit(1)
    assert manage.items.count() == 0
    manage.people.setCurrentRow(1)
    assert manage.items.count() == 1
    set_language("ru")
    try:
        assert manage.windowTitle() == tr("library.manage")
        assert manage.people.item(0).text() == "Я"
    finally:
        set_language("en")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_menu_thumbnail_is_painted(
    signing_window: MainWindow, qtbot: QtBot, qapp: QApplication, theme: str
) -> None:
    menu = signing_window.editing.signature_menu
    _create(signing_window, qtbot, "Alex")
    apply_theme(qapp, theme)
    try:
        menu.menu.popup(menu.button.mapToGlobal(QPoint()))
        qtbot.waitUntil(menu.menu.isVisible)
        entry = next(
            action.defaultWidget()
            for action in menu.menu.actions()
            if isinstance(action, QWidgetAction)
        )
        thumb = next(
            label for label in entry.findChildren(QLabel) if not label.pixmap().isNull()
        )
        shot = menu.menu.grab().toImage()
        dpr = shot.devicePixelRatio()
        box = QRect(thumb.mapTo(menu.menu, QPoint()) * dpr, thumb.size() * dpr)
        box = box.adjusted(4, 4, -4, -4)
        box = box.intersected(shot.rect())
        colors = [
            shot.pixelColor(x, y)
            for x in range(box.left(), box.right())
            for y in range(box.top(), box.bottom())
        ]
        assert any(c.red() > 230 and c.green() > 230 and c.blue() > 230 for c in colors)
        assert any(c.blue() - c.red() > 20 for c in colors)
    finally:
        menu.menu.close()
        apply_theme(qapp, "system")


def test_signature_hotkey_focus_and_resize(
    signing_window: MainWindow, qtbot: QtBot
) -> None:
    window = signing_window
    view = window.pages
    item = _create(window, qtbot, "Alex")
    window.search_bar.activate()
    qtbot.keyClick(window.search_bar.input, Qt.Key.Key_1)
    assert window.editing.tools.signature_id is None
    view.setFocus()
    for modifier in (
        Qt.KeyboardModifier.ControlModifier,
        Qt.KeyboardModifier.ShiftModifier,
        Qt.KeyboardModifier.AltModifier,
    ):
        qtbot.keyClick(view, Qt.Key.Key_1, modifier)
        assert window.editing.tools.signature_id is None
    qtbot.keyClick(view, Qt.Key.Key_1)
    assert window.editing.tools.signature_id == item.id
    qtbot.keyClick(view, Qt.Key.Key_Escape)
    assert window.editing.tools.signature_id is None
    qtbot.keyClick(view, Qt.Key.Key_1)
    point = view.mapFromScene(view.pages[0].mapToScene(QPointF(5, 5)))
    qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=point)
    (placed,) = view.editing_overlay.model.items()
    assert window.document is not None
    frame = placed.frame(window.document.geometry(0))
    box = frame_box(placed, frame)
    assert box.topLeft() == QPointF()
    small = frame_box(resize(placed, frame, QPointF(1, 1), 2), frame)
    large = frame_box(resize(placed, frame, QPointF(5000, 5000), 2), frame)
    assert small.width() == pytest.approx(12)
    assert large.right() == pytest.approx(frame.display_size[0])
    for result in (small, large):
        assert result.width() / result.height() == pytest.approx(
            item.width / item.height, rel=0.001
        )


def test_menu_row_geometry_and_keyboard(
    signing_window: MainWindow, qtbot: QtBot
) -> None:
    menu = signing_window.editing.signature_menu.menu
    item = _create(signing_window, qtbot, "Алекс")
    other = _create(signing_window, qtbot, "А.Э.", initials=True)  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
    long_name = "Александра Константиновна " * 2
    signing_window.editing.library.rename_item(other.id, long_name)
    menu.popup(signing_window.mapToGlobal(QPoint(20, 20)))
    qtbot.waitUntil(menu.isVisible)
    shot = menu.grab().toImage()
    dpr = shot.devicePixelRatio()
    entries = [
        cast(SignatureRow, action.defaultWidget())
        for action in menu.actions()
        if isinstance(action, QWidgetAction)
    ]
    for row in entries:
        thumb = next(
            label for label in row.findChildren(QLabel) if not label.pixmap().isNull()
        )
        assert row.height() >= thumb.pixmap().deviceIndependentSize().height() + 8
        assert thumb.pixmap().devicePixelRatio() == dpr
        for label in (row.title, row.kind):
            assert label.height() >= label.sizeHint().height()
            top = label.mapTo(menu, QPoint())
            x0, y0 = round(top.x() * dpr), round(top.y() * dpr)
            x1, y1 = x0 + int(label.width() * dpr), y0 + int(label.height() * dpr)
            bg = shot.pixel(x1 - 1, y0)
            assert (
                sum(
                    shot.pixel(x, y) != bg for x in range(x0, x1) for y in range(y0, y1)
                )
                > 12
            )
    assert entries[0].title.text() == item.label
    assert entries[1].title.text().endswith("…")
    assert (
        entries[1].title.toolTip() == signing_window.editing.library.get(other.id).label
    )
    for key in (Qt.Key.Key_Down, Qt.Key.Key_Down, Qt.Key.Key_Up, Qt.Key.Key_Return):
        qtbot.keyClick(menu, key)
    assert signing_window.editing.tools.signature_id == item.id
