import sys
from pathlib import Path
from unittest.mock import Mock

import pymupdf
import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QUndoCommand
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QMessageBox, QPushButton
from pytestqt.qtbot import QtBot

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.share import (
    ShareChoice,
    ShareResult,
    ShareService,
    ShareTarget,
    TargetId,
)
from pdf_signer.core.share.linux import LinuxBackend
from pdf_signer.core.share.linux_env import LinuxEnv
from pdf_signer.core.share.runner import LaunchStatus, launch, run
from pdf_signer.i18n import tr
from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow


class Backend:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Path, str | None]] = []
        self.command: list[str] = []

    def targets(self) -> list[ShareTarget]:
        return [
            ShareTarget("future_platform", "share.mail", available=True),
            ShareTarget(
                "another_target",
                "share.phone",
                available=True,
                choices=(ShareChoice("one", "One"), ShareChoice("two", "Two & phone")),
            ),
            ShareTarget(
                TargetId.SHOW_IN_FOLDER,
                "share.show_in_folder",
                available=True,
                hint_key="share.hint.webmail",
            ),
        ]

    def share(self, target_id: str, path: Path, choice: str | None) -> ShareResult:
        self.calls.append((target_id, path, choice))
        if self.command and launch(self.command, grace=2.0) != LaunchStatus.STARTED:
            return ShareResult(ok=False, error_key="share.error.failed")
        return ShareResult(ok=True)


@pytest.fixture
def window(qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MainWindow:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("HOME", str(tmp_path))
    created = MainWindow(Settings(language="en"))
    qtbot.addWidget(created)
    created.show()
    return created


def _open_menu(window: MainWindow, qtbot: QtBot) -> QMenu:
    window.actions["share"].trigger()
    qtbot.waitUntil(lambda: isinstance(QApplication.activePopupWidget(), QMenu))
    popup = QApplication.activePopupWidget()
    assert isinstance(popup, QMenu)
    return popup


def _find(menu: QMenu, key: str) -> QAction:
    return next(action for action in menu.actions() if action.text() == tr(key))


def _pick(menu: QMenu, action: QAction, qtbot: QtBot) -> None:
    qtbot.mouseClick(
        menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(action).center()
    )


def test_share_builds_menu_from_backend_and_copies_a_file(
    window: MainWindow, qtbot: QtBot, tmp_path: Path
) -> None:
    action = window.actions["share"]
    assert not action.isEnabled()
    assert action in window.file_menu.actions()
    assert action in window.toolbar.actions()
    path = tmp_path / "Резюме '2026'.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(path)
    assert window.open_pdf(path)
    window.editing.sharing.service = ShareService(Backend())
    menu = _open_menu(window, qtbot)
    assert _find(menu, "share.mail").isEnabled()
    assert not any(item.text() == tr("share.telegram") for item in menu.actions())
    hint = _find(menu, "share.hint.webmail")
    assert not hint.isEnabled()
    assert menu.actions().count(hint) == 1
    submenu = _find(menu, "share.phone").menu()
    assert isinstance(submenu, QMenu)
    assert [item.text() for item in submenu.actions()] == ["One", "Two && phone"]
    _pick(menu, _find(menu, "share.copy_file"), qtbot)
    qtbot.waitUntil(action.isEnabled)
    clipboard = QApplication.clipboard()
    try:
        mime = clipboard.mimeData()
        # Qt uses forward slashes when decoding Windows file URLs.
        assert [Path(url.toLocalFile()) for url in mime.urls()] == [path]
        assert mime.hasFormat("text/uri-list")
        assert bytes(mime.data("x-special/gnome-copied-files").data()).startswith(
            b"copy\nfile://"
        )
    finally:
        clipboard.clear()


def _choose_save_button(key: str) -> None:
    dialog = QApplication.activeModalWidget()
    if isinstance(dialog, QMessageBox):
        for button in dialog.findChildren(QPushButton):
            if button.text() == tr(key):
                button.click()
                return
        dialog.reject()


@pytest.mark.parametrize("target_name", ["evernote", "yahoo"])
def test_web_target_copies_file_and_shows_hint_even_when_reveal_fails(
    window: MainWindow, qtbot: QtBot, tmp_path: Path, target_name: str
) -> None:
    path = tmp_path / "Резюме '2026'.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(path)
    assert window.open_pdf(path)
    launcher = Mock(side_effect=[LaunchStatus.STARTED, LaunchStatus.FAILED])
    programs = {"xdg-open": "/usr/bin/xdg-open"}
    env = LinuxEnv(programs.get, run, launcher, (), tmp_path)
    window.editing.sharing.service = ShareService(LinuxBackend(env))

    menu = _open_menu(window, qtbot)
    hint = tr(f"share.hint.{target_name}")
    target = _find(menu, f"share.{target_name}_web")
    assert target.toolTip() == hint
    clipboard = QApplication.clipboard()
    try:
        _pick(menu, target, qtbot)
        qtbot.waitUntil(lambda: window.statusBar().currentMessage() == hint)
        mime = clipboard.mimeData()
        assert [Path(url.toLocalFile()) for url in mime.urls()] == [path]
    finally:
        clipboard.clear()


def test_unsaved_share_cancel_and_save_as_use_the_actual_saved_path(
    window: MainWindow, qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf = pymupdf.open()
    pdf.new_page()
    window.set_document(PdfDocument(pdf))
    backend = Backend()
    window.editing.sharing.service = ShareService(backend)
    QTimer.singleShot(0, lambda: _choose_save_button("share.cancel"))
    window.actions["share"].trigger()
    assert not backend.calls
    assert window.document is not None
    assert window.document.path is None
    path = tmp_path / "Saved Резюме.pdf"
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *_args, **_kwargs: (str(path), "")
    )
    QTimer.singleShot(0, lambda: _choose_save_button("share.save_as"))
    menu = _open_menu(window, qtbot)
    _pick(menu, _find(menu, "share.mail"), qtbot)
    qtbot.waitUntil(lambda: bool(backend.calls) and window.actions["share"].isEnabled())
    assert path.is_file()
    assert backend.calls == [("future_platform", path, None)]


def test_launcher_failure_reaches_ui_without_blocking_it(
    window: MainWindow, qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "signed.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(path)
    assert window.open_pdf(path)
    backend = Backend()
    go = tmp_path / "go"
    backend.command = [
        sys.executable,
        "-c",
        "import sys, time\n"
        "from pathlib import Path\n"
        "deadline = time.monotonic() + 20\n"
        "while not Path(sys.argv[1]).exists() and time.monotonic() < deadline:\n"
        "    time.sleep(0.01)\n"
        "raise SystemExit(3)\n",
        str(go),
    ]
    window.editing.sharing.service = ShareService(backend)
    errors: list[str] = []

    def record_error(box: QMessageBox) -> int:
        errors.append(box.text())
        return 0

    monkeypatch.setattr(QMessageBox, "exec", record_error)
    menu = _open_menu(window, qtbot)
    heartbeat: list[bool] = []
    _pick(menu, _find(menu, "share.mail"), qtbot)
    QTimer.singleShot(5, lambda: heartbeat.append(window.actions["share"].isEnabled()))
    qtbot.waitUntil(lambda: bool(heartbeat), timeout=30_000)
    assert heartbeat == [False], f"GUI heartbeat ran after launch finished: {errors!r}"
    go.touch()

    def finished() -> None:
        assert errors or window.actions["share"].isEnabled(), (
            f"Share worker is still busy. Errors received: {errors!r}"
        )

    qtbot.waitUntil(finished, timeout=30_000)
    assert errors, "Launcher grace elapsed before the child failure was reported"
    assert errors == [tr("share.error.failed")]


def test_pending_edit_after_discovery_prevents_share(
    window: MainWindow, qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "saved.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(path)
    assert window.open_pdf(path)
    backend = Backend()
    window.editing.sharing.service = ShareService(backend)
    menu = _open_menu(window, qtbot)
    errors: list[str] = []

    def finish_text(*, commit: bool) -> bool:
        assert commit
        window.undo_stack.push(QUndoCommand())
        return True

    with monkeypatch.context() as patch:
        patch.setattr(window.pages.editing_overlay, "finish_text", finish_text)
        patch.setattr(window, "_open_error", errors.append)
        _pick(menu, _find(menu, "share.mail"), qtbot)
    assert errors == ["share.error.file"]
    assert not backend.calls
    assert not window.undo_stack.isClean()
    window.undo_stack.setClean()


@pytest.mark.parametrize("replace_before_menu", [True, False])
def test_replaced_saved_path_is_rejected(
    window: MainWindow,
    qtbot: QtBot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    replace_before_menu: bool,
) -> None:
    path = tmp_path / "signed.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(path)
    assert window.open_pdf(path)
    replacement = tmp_path / "replacement.pdf"
    replacement.write_bytes(b"different file")
    backend = Backend()
    window.editing.sharing.service = ShareService(backend)
    errors: list[str] = []
    monkeypatch.setattr(window, "_open_error", errors.append)
    if replace_before_menu:
        replacement.replace(path)
    menu = _open_menu(window, qtbot)
    if not replace_before_menu:
        replacement.replace(path)
    _pick(menu, _find(menu, "share.mail"), qtbot)
    qtbot.waitUntil(window.actions["share"].isEnabled)
    assert not backend.calls
    assert errors == ["share.error.file"]
