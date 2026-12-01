import os
import stat
import sys
from pathlib import Path

import pytest
from platform_marks import posix_only
from PySide6.QtWidgets import QLabel
from pytestqt.qtbot import QtBot

from pdf_signer import paths
from pdf_signer.core.platform import HostOs
from pdf_signer.i18n import set_language, tr, translator
from pdf_signer.library.imaging import make_png
from pdf_signer.library.model import SIGNATURE, LibraryItem
from pdf_signer.library.store import Library
from pdf_signer.settings import Settings
from pdf_signer.ui.library_dialog import LibraryDialog
from pdf_signer.ui.main_window import MainWindow


@posix_only("POSIX group permissions")
@pytest.mark.parametrize(
    "group_case", ["private", "shared", "extra_member", "extra_primary"]
)
def test_library_behind_group_writable_ancestors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, qtbot: QtBot, group_case: str
) -> None:
    home = tmp_path / "home"
    local, share, item, png = _prepare_library(home, monkeypatch)
    files = [share / "pdf-signer" / "library.sqlite3"]
    before = _snapshot(files)
    _fake_accounts(monkeypatch, group_case, home, share)
    local.chmod(0o775)
    share.chmod(0o775)
    if group_case == "private":
        _check_private(item, png, local, share)
    else:
        _check_shared(qtbot)
    assert _snapshot(files) == before


def _prepare_library(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Path, LibraryItem, bytes]:
    local, share = home / ".local", home / ".local" / "share"
    monkeypatch.setattr(paths, "current_os", lambda: HostOs.LINUX)
    monkeypatch.setenv("XDG_DATA_HOME", str(share))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(share))
    library = Library()
    png = make_png(bytes([255]) * 1200, 600, 2, (0, 0, 0))
    item = library.add_item("p_me", SIGNATURE, png, label="Existing", source="scan")
    Settings(theme="dark").save()
    return local, share, item, png


def _fake_accounts(
    monkeypatch: pytest.MonkeyPatch, group_case: str, home: Path, share: Path
) -> None:
    if sys.platform == "win32":
        raise RuntimeError("The POSIX test must be skipped before calling this helper")
    import grp  # noqa: PLC0415  # PY-IMP-5: Import POSIX-only modules after pytest applies the platform guard.
    import pwd  # noqa: PLC0415  # PY-IMP-5: Import POSIX-only modules after pytest applies the platform guard.

    uid, gid = os.geteuid(), share.stat().st_gid
    account = pwd.struct_passwd(("signer", "", uid, gid, "", str(home), ""))
    name = "shared" if group_case == "shared" else "signer"
    members = ["other"] if group_case == "extra_member" else []
    group = grp.struct_group((name, "", gid, members))
    accounts = [account]
    if group_case == "extra_primary":
        accounts.append(pwd.struct_passwd(("other", "", uid + 1, gid, "", "/", "")))
    monkeypatch.setattr(pwd, "getpwuid", lambda _: account)
    monkeypatch.setattr(pwd, "getpwall", lambda: accounts)
    monkeypatch.setattr(grp, "getgrgid", lambda _: group)


def _check_private(item: LibraryItem, png: bytes, local: Path, share: Path) -> None:
    reopened = Library()
    assert reopened.items() == [item]
    assert reopened.png_bytes(item.id) == png
    assert Settings.load().theme == "dark"
    Settings(theme="light").save()
    assert Settings.load().theme == "light"
    for directory in (local, share):
        assert stat.S_IMODE(directory.stat().st_mode) == 0o775


def _check_shared(qtbot: QtBot) -> None:
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    window.show()
    menu = window.editing.signature_menu
    dialog = LibraryDialog(window.editing.library, window)
    qtbot.addWidget(dialog)
    dialog.show()
    previous = translator.language
    try:
        for language in ("en", "ru"):
            set_language(language)
            message = tr("library.open_permissions")
            assert message != "library.open_permissions"
            assert menu.button.isEnabled()
            assert any(action.text() == message for action in menu.menu.actions())
            assert any(
                label.isVisible() and label.text() == message
                for label in window.statusBar().findChildren(QLabel)
            )
            assert any(
                label.isVisible() and label.text() == message
                for label in dialog.findChildren(QLabel)
            )
    finally:
        set_language(previous)
        dialog.close()
        window.close()
    assert Settings.load().theme == "system"
    with pytest.raises(PermissionError):
        Settings(theme="light").save()


def _snapshot(files: list[Path]) -> list[tuple[bytes, int, int]]:
    return [
        (file.read_bytes(), file.stat().st_mode, file.stat().st_mtime_ns)
        for file in files
    ]
