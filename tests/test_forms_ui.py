from pathlib import Path

import pymupdf
import pytest
from form_factory import build_form_pdf
from PySide6.QtCore import Qt
from PySide6.QtGui import QInputMethodEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QLineEdit,
    QListWidget,
    QMessageBox,
)
from pytestqt.qtbot import QtBot

from pdf_signer.core.forms_model import FieldKind
from pdf_signer.i18n import set_language, tr
from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow

Left = Qt.MouseButton.LeftButton
Key = Qt.Key
Shift = Qt.KeyboardModifier.ShiftModifier
Button = QMessageBox.StandardButton


@pytest.fixture
def window(qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MainWindow:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(QMessageBox, "question", lambda *_args: Button.Discard)
    path = tmp_path / "fields.pdf"
    build_form_pdf(path)
    result = MainWindow(Settings(language="en"))
    qtbot.addWidget(result)
    result.resize(1100, 850)
    result.show()
    assert result.open_pdf(path)
    result.pages.setFocus()
    qtbot.waitUntil(lambda: result.pages.hasFocus())
    return result


def test_click_text_commit_and_undo(
    window: MainWindow, qtbot: QtBot, qapp: QApplication
) -> None:
    view = window.pages
    forms = window.editing.forms
    thumbnail = window.thumbnails.model
    qtbot.waitUntil(lambda: 0 in thumbnail.pixmaps)
    original_preview = thumbnail.pixmaps[0].cacheKey()
    mark = forms.highlights[0][0]
    qtbot.mouseClick(
        view.viewport(), Left, pos=view.mapFromScene(mark.sceneBoundingRect().center())
    )
    editor = forms.editor
    assert editor is not None
    assert editor.geometry() == mark.rect()
    control = editor.control
    assert isinstance(control, QLineEdit)
    qtbot.keyClicks(view.viewport(), "Latin ")
    event = QInputMethodEvent()
    event.setCommitString("Привет")
    qapp.sendEvent(view, event)
    qtbot.keyClick(view.viewport(), Key.Key_Return)
    qtbot.waitUntil(lambda: forms.editor is None)
    assert window.document is not None
    assert window.document.forms.fields(0)[0].value == "Latin Привет"
    qtbot.waitUntil(lambda: 0 in thumbnail.pixmaps)
    edited_preview = thumbnail.pixmaps[0].cacheKey()
    assert edited_preview != original_preview
    assert window.windowTitle() == tr("title_modified", name="fields.pdf")
    window.actions["undo"].trigger()
    assert window.document.forms.fields(0)[0].value == ""
    assert window.undo_stack.isClean()
    qtbot.waitUntil(lambda: 0 in thumbnail.pixmaps)
    assert thumbnail.pixmaps[0].cacheKey() != edited_preview
    window.actions["redo"].trigger()
    assert window.document.forms.fields(0)[0].value == "Latin Привет"


def test_view_tab_walks_into_rotated_page_and_back(
    window: MainWindow, qtbot: QtBot
) -> None:
    view = window.pages
    forms = window.editing.forms
    qtbot.keyClick(view, Key.Key_Tab)
    assert forms.current is not None
    assert forms.current.name == "Single line"
    assert forms.editor is not None
    qtbot.keyClicks(forms.editor.control, "Sample")
    qtbot.keyClick(forms.editor.control, Key.Key_Tab)
    assert forms.current.name == "Multiple lines"
    for _ in range(5):
        qtbot.keyClick(forms.editor.control if forms.editor else view, Key.Key_Tab)
    assert forms.current.page == 1
    assert forms.editor is not None
    highlighted = next(
        item for item in forms.highlights[1] if item.field.xref == forms.current.xref
    )
    assert forms.editor.geometry() == highlighted.rect()
    assert (
        view.viewport()
        .rect()
        .contains(view.mapFromScene(highlighted.sceneBoundingRect().center()))
    )
    qtbot.keyClick(forms.editor.control, Key.Key_Tab, modifier=Shift)
    assert forms.current.kind == FieldKind.LIST
    assert forms.current.page == 0
    assert window.document is not None
    assert window.document.forms.fields(0)[0].value == "Sample"


def test_highlight_setting_and_page_operations(window: MainWindow) -> None:
    forms = window.editing.forms
    window.actions["form.highlight"].trigger()
    assert not window.settings.form_highlight
    assert not forms.highlights[0][0].isVisible()
    assert not Settings.load().form_highlight
    window.actions["form.highlight"].trigger()
    assert forms.highlights[0][0].isVisible()
    old = forms.highlights[0][0].rect()
    window.editing.pages.rotate(90)
    assert forms.highlights[0][0].rect() != old
    window.editing.pages.delete()
    assert forms.highlights[0][0].field.page == 1
    window.actions["undo"].trigger()
    assert forms.highlights[0][0].field.page == 0


def test_buttons_and_choice_editors_use_live_fields(
    window: MainWindow, qtbot: QtBot
) -> None:
    view = window.pages
    controller = window.editing.forms
    assert window.document is not None
    forms = window.document.forms
    for label in ("First", "Second", "Yes"):
        mark = next(
            item for item in controller.highlights[0] if item.field.on_state == label
        )
        view.ensureVisible(mark)
        qtbot.mouseClick(
            view.viewport(),
            Left,
            pos=view.mapFromScene(mark.sceneBoundingRect().center()),
        )
    assert [field.on_state for field in forms.fields(0) if field.selected] == [
        "Second",
        "Yes",
    ]
    window.actions["undo"].trigger()
    assert [field.on_state for field in forms.fields(0) if field.selected] == ["Second"]
    list_mark = next(
        item for item in controller.highlights[0] if item.field.kind == FieldKind.LIST
    )
    view.ensureVisible(list_mark)
    qtbot.mouseClick(
        view.viewport(),
        Left,
        pos=view.mapFromScene(list_mark.sceneBoundingRect().center()),
    )
    assert controller.editor is not None
    choices = controller.editor.control
    assert isinstance(choices, QListWidget)
    qtbot.mouseClick(
        choices.viewport(), Left, pos=choices.visualItemRect(choices.item(1)).center()
    )
    qtbot.waitUntil(lambda: controller.editor is None)
    assert forms.fields(0)[-1].value == ("Beta",)
    window.actions["form.next"].trigger()
    assert controller.editor is not None
    combo = controller.editor.control
    assert isinstance(combo, QComboBox)
    qtbot.keyClick(combo, Key.Key_Down)
    qtbot.keyClick(combo, Key.Key_Return)
    qtbot.waitUntil(lambda: controller.editor is None)
    assert forms.fields(1)[0].value == "One"
    window.actions["undo"].trigger()
    assert forms.fields(1)[0].value == ""


def test_signed_save_warns_and_flatten_keeps_source(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert window.document is not None
    source = window.document.path
    assert source is not None
    with pymupdf.open(source) as pdf:
        form = next(
            widget
            for widget in pdf[1].widgets()
            if widget.field_type == pymupdf.PDF_WIDGET_TYPE_SIGNATURE
        )
        _, owner = pdf.xref_get_key(form.xref, "Parent")
        pdf.xref_set_key(
            int(owner.split()[0]), "V", "<< /Type /Sig /Contents <ABCD> >>"
        )
        signed = tmp_path / "signed.pdf"
        pdf.save(signed)
    assert window.open_pdf(signed)
    before = signed.read_bytes()
    target = tmp_path / "signed_flat.pdf"
    questions: list[str] = []

    def cancel(
        _window: MainWindow, _title: str, message: str, *_buttons: object
    ) -> QMessageBox.StandardButton:
        questions.append(message)
        return Button.No

    monkeypatch.setattr(QMessageBox, "question", cancel)
    assert not window.editing.saving.write(target, overwrite=False)
    assert questions == [tr("form.sig_warning")]
    assert not target.exists()
    monkeypatch.setattr(QMessageBox, "question", lambda *_args: Button.Yes)

    def choose_path(*args: object, **_kwargs: object) -> tuple[str, str]:
        assert args[2] == str(target)
        return str(target), ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose_path)
    window.actions["form.flatten"].trigger()
    assert signed.read_bytes() == before
    with pymupdf.open(target) as flat:
        assert not list(flat[1].widgets())


def test_xfa_notice_is_translated(window: MainWindow, tmp_path: Path) -> None:
    source = tmp_path / "xfa.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.xref_set_key(pdf.pdf_catalog(), "AcroForm", "<< /XFA [] >>")
        pdf.save(source)
    assert window.open_pdf(source)
    notice = window.editing.form_actions.notice
    assert notice.isVisible()
    assert notice.text() == tr("form.xfa")
    set_language("ru")
    try:
        assert notice.text() == tr("form.xfa")
    finally:
        set_language("en")
