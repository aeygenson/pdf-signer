import pymupdf
import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox

from pdf_signer.core.document import PdfDocument, PdfPasswordError
from pdf_signer.i18n import tr
from pdf_signer.settings import Settings
from pdf_signer.ui import password_dialog
from pdf_signer.ui.main_window import MainWindow

PASSWORD = "private-opening-secret"


def encrypted_pdf(path, password):
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((100, 100), "Bank statement")
        pdf.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password,
                 owner_pw="owner-only-secret", permissions=pymupdf.PDF_PERM_ACCESSIBILITY)
    return path


def assert_unencrypted(path):
    with pymupdf.open(path) as pdf:
        assert not pdf.needs_pass and not pdf.is_encrypted
        assert pdf.xref_get_key(-1, "Encrypt") == ("null", "null")
        permissions = pymupdf.PDF_PERM_PRINT | pymupdf.PDF_PERM_COPY | pymupdf.PDF_PERM_MODIFY
        assert pdf.permissions & permissions == permissions
        assert pdf[0].search_for("Bank statement")


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    widget = MainWindow(Settings(language="en"))
    qtbot.addWidget(widget)
    return widget


def test_bad_then_correct_password_and_save_as(window, tmp_path, monkeypatch, caplog):
    source = encrypted_pdf(tmp_path / "private.pdf", PASSWORD)
    original = source.read_bytes()
    for password, wrong in ((None, False), ("mistyped", True)):
        with pytest.raises(PdfPasswordError) as caught:
            PdfDocument.open(source, password)
        assert caught.value.wrong is wrong and str(caught.value) == "error.password"
    replies = iter(["mistyped", PASSWORD])
    flags = []
    def ask(parent, wrong):
        flags.append(wrong)
        return next(replies)
    monkeypatch.setattr(password_dialog, "ask_password", ask)
    assert window.open_pdf(source)
    assert flags == [False, True] and window.document.was_encrypted
    assert PASSWORD not in repr(vars(window.document))
    target = tmp_path / "plain.pdf"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **kw: (str(target), ""))
    assert window.editing.saving.save_as()
    assert_unencrypted(target)
    settings_path, = tmp_path.rglob("settings.json")
    assert PASSWORD not in settings_path.read_text()
    assert PASSWORD not in repr(vars(window)) and PASSWORD not in caplog.text
    assert source.read_bytes() == original


@pytest.mark.parametrize("answers", [(None,), ("wrong", None)])
def test_password_cancel_keeps_previous_document(window, tmp_path, monkeypatch, pdf_factory, answers):
    assert window.open_pdf(pdf_factory())
    previous = window.document
    replies = iter(answers)
    monkeypatch.setattr(password_dialog, "ask_password", lambda *_: next(replies))
    assert not window.open_pdf(encrypted_pdf(tmp_path / "private.pdf", PASSWORD))
    assert window.document is previous


def test_permission_only_opens_without_prompt_and_saves_plain(window, tmp_path, monkeypatch):
    source = encrypted_pdf(tmp_path / "restricted.pdf", "")
    monkeypatch.setattr(password_dialog, "ask_password", lambda *_: pytest.fail("Unexpected password prompt"))
    assert window.open_pdf(source)
    assert window.document.was_encrypted
    window.actions["page.right"].trigger()
    messages = []
    def confirm(parent, title, message, buttons, default):
        messages.append(message)
        assert default == QMessageBox.StandardButton.No
        return QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, "question", confirm)
    assert window.editing.saving.save()
    assert tr("save.unencrypted") in messages[0]
    assert not window.document.was_encrypted
    assert_unencrypted(source)
    assert window.document.rotation(0) == 90
