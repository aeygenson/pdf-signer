import os
import stat
from pathlib import Path
from typing import NoReturn

import pymupdf
import pytest
from conftest import PdfFactory
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget
from pytestqt.qtbot import QtBot

from pdf_signer.core import save
from pdf_signer.core.document import PdfDocument, PdfPasswordError
from pdf_signer.i18n import tr
from pdf_signer.settings import Settings
from pdf_signer.ui import password_dialog
from pdf_signer.ui.main_window import MainWindow

PASSWORD = "private-opening-secret"  # noqa: S105  # PY-SEC-4: Synthetic fixture text used exclusively by tests.


Button = QMessageBox.StandardButton


def encrypted_pdf(path: Path, password: str) -> Path:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((100, 100), "Bank statement")
        pdf.save(
            path,
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw="owner-only-secret",
            permissions=pymupdf.PDF_PERM_ACCESSIBILITY,
        )
    return path


def assert_unencrypted(path: Path) -> None:
    with pymupdf.open(path) as pdf:
        assert not pdf.needs_pass
        assert not pdf.is_encrypted
        assert pdf.xref_get_key(-1, "Encrypt") == ("null", "null")
        permissions = (
            pymupdf.PDF_PERM_PRINT | pymupdf.PDF_PERM_COPY | pymupdf.PDF_PERM_MODIFY
        )
        assert pdf.permissions & permissions == permissions
        assert pdf[0].search_for("Bank statement")


@pytest.fixture
def window(qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MainWindow:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    widget = MainWindow(Settings(language="en"))
    qtbot.addWidget(widget)
    return widget


def test_bad_then_correct_password_and_save_as(
    window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    source = encrypted_pdf(tmp_path / "private.pdf", PASSWORD)
    original = source.read_bytes()
    for password, wrong in ((None, False), ("mistyped", True)):
        with pytest.raises(PdfPasswordError) as caught:
            PdfDocument.open(source, password)
        assert caught.value.wrong is wrong
        assert str(caught.value) == "error.password"
    replies = iter(["mistyped", PASSWORD])
    flags = []

    def ask(_parent: QWidget, wrong: bool) -> str:  # noqa: FBT001  # PY-DEF-3: Match the patched password prompt callback.
        flags.append(wrong)
        return next(replies)

    monkeypatch.setattr(password_dialog, "ask_password", ask)
    assert window.open_pdf(source)
    assert flags == [False, True]
    assert window.document is not None
    assert window.document.was_encrypted
    assert PASSWORD not in repr(vars(window.document))
    target = tmp_path / "plain.pdf"
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *_a, **_kw: (str(target), "")
    )
    assert window.editing.saving.save_as()
    assert_unencrypted(target)
    (settings_path,) = tmp_path.rglob("settings.json")
    assert PASSWORD not in settings_path.read_text()
    assert PASSWORD not in repr(vars(window))
    assert PASSWORD not in caplog.text
    assert source.read_bytes() == original


@pytest.mark.parametrize("answers", [(None,), ("wrong", None)])
def test_password_cancel_keeps_previous_document(
    window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    pdf_factory: PdfFactory,
    answers: tuple[str | None, ...],
) -> None:
    assert window.open_pdf(pdf_factory())
    previous = window.document
    replies = iter(answers)
    monkeypatch.setattr(password_dialog, "ask_password", lambda *_: next(replies))
    assert not window.open_pdf(encrypted_pdf(tmp_path / "private.pdf", PASSWORD))
    assert window.document is previous


def test_permission_only_opens_without_prompt_and_saves_plain(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = encrypted_pdf(tmp_path / "restricted.pdf", "")
    monkeypatch.setattr(
        password_dialog,
        "ask_password",
        lambda *_: pytest.fail("Unexpected password prompt"),
    )
    assert window.open_pdf(source)
    assert window.document is not None
    assert window.document.was_encrypted
    window.actions["page.right"].trigger()
    messages = []

    def confirm(
        _parent: QWidget, _title: str, message: str, _buttons: Button, default: Button
    ) -> Button:
        messages.append(message)
        assert default == QMessageBox.StandardButton.No
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", confirm)
    monkeypatch.setattr(window, "_open_error", pytest.fail)
    assert window.editing.saving.save()
    assert tr("save.unencrypted") in messages[0]
    assert not window.document.was_encrypted
    assert_unencrypted(source)
    assert window.document.rotation(0) == 90


@pytest.mark.skipif(os.name != "posix", reason="POSIX mode bits")
@pytest.mark.parametrize("overwrite", [True, False])
@pytest.mark.parametrize("password", [PASSWORD, ""])
def test_plaintext_staging_and_destination_are_private(
    window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    overwrite: bool,
    password: str,
) -> None:
    source = encrypted_pdf(tmp_path / "private.pdf", password)
    target = source if overwrite else tmp_path / "existing.pdf"
    if not overwrite:
        target.write_bytes(b"old target")
    target.chmod(0o644)
    original = target.read_bytes()
    window.set_document(PdfDocument.open(source, password))
    observed_modes = []
    verify = save.verify_pdf

    def fail_verification(path: Path, expected_pages: int) -> NoReturn:
        verify(path, expected_pages)
        observed_modes.append(stat.S_IMODE(path.stat().st_mode))
        raise save.SaveError("save.verify")

    monkeypatch.setattr(save, "verify_pdf", fail_verification)
    monkeypatch.setattr(window, "_open_error", lambda _key: None)
    assert not window.editing.saving.write(target, overwrite=overwrite)
    assert observed_modes == [0o600]
    assert target.read_bytes() == original
    assert stat.S_IMODE(target.stat().st_mode) == 0o644
    assert not list(tmp_path.glob(f".{target.name}.*.tmp"))

    monkeypatch.setattr(save, "verify_pdf", verify)
    assert window.editing.saving.write(target, overwrite=overwrite)
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert_unencrypted(target)
