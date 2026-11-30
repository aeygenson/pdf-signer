import ctypes
import sys
from pathlib import Path

import pytest
from conftest import PdfFactory
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from pdf_signer.app import create_window
from pdf_signer.core.platform import system_probe
from pdf_signer.core.share import ShareResult, ShareService, TargetId
from pdf_signer.core.share.host_env import system_host_env
from pdf_signer.core.share.runner import LaunchStatus, launch, run
from pdf_signer.core.share.windows_files import explorer_exe, show_in_folder
from pdf_signer.settings import Settings

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Native Windows APIs")
_CF_HDROP = 15


def test_windows_isolated_mapi_helper_exports_unicode_entry_point() -> None:
    result = run(
        [sys.executable, "-I", "-m", "pdf_signer.core.share.windows_mapi", "--probe"],
        timeout=10,
    )
    assert result.returncode == 0, result
    assert result.stdout == ""


def test_windows_registry_and_webmail_fallback() -> None:
    probe = system_probe()
    assert probe.registry(
        "HKLM", r"Software\Microsoft\Windows\CurrentVersion", "ProgramFilesDir"
    )
    assert probe.registry("HKLM", r"Software\PDFSignerMissingShareTestKey", "") is None
    targets = {target.id: target for target in ShareService().targets(refresh=True)}
    assert TargetId.MAIL not in targets
    assert targets[TargetId.SHOW_IN_FOLDER].hint_key == "share.hint.webmail"
    assert targets[TargetId.COPY_FILE].hint_key == "share.hint.webmail"


def test_windows_explorer_reveal_starts(tmp_path: Path) -> None:
    path = tmp_path / "Договор №1.pdf"
    path.touch()
    env = system_host_env()
    assert explorer_exe(env) is not None
    assert show_in_folder(env, path).ok


def test_windows_create_process_passes_argument_verbatim(tmp_path: Path) -> None:
    path = str(tmp_path / "Договор №1 ' \" $(calc) ` ; & %PATH%.pdf")
    output = tmp_path / "argv.txt"
    program = (
        "import sys; from pathlib import Path; "
        "Path(sys.argv[1]).write_bytes(sys.argv[2].encode('utf-8'))"
    )
    assert (
        launch([sys.executable, "-c", program, str(output), path], grace=10)
        == LaunchStatus.STARTED
    )
    assert output.read_bytes() == path.encode("utf-8")


def _clipboard_file_list() -> list[str]:
    if sys.platform != "win32":
        pytest.fail("CF_HDROP is a Windows clipboard format")
    user = ctypes.WinDLL("user32.dll", use_last_error=True)
    shell = ctypes.WinDLL("shell32.dll", use_last_error=True)
    user.OpenClipboard.argtypes = [ctypes.c_void_p]
    user.IsClipboardFormatAvailable.argtypes = [ctypes.c_uint]
    user.GetClipboardData.argtypes = [ctypes.c_uint]
    user.GetClipboardData.restype = ctypes.c_void_p
    query = shell.DragQueryFileW
    query.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint]
    query.restype = ctypes.c_uint
    assert user.IsClipboardFormatAvailable(_CF_HDROP), "Qt did not publish CF_HDROP"
    assert user.OpenClipboard(None), (
        f"Cannot open native clipboard ({ctypes.get_last_error()})"
    )
    try:
        handle = user.GetClipboardData(_CF_HDROP)
        assert handle, f"Cannot read CF_HDROP ({ctypes.get_last_error()})"
        paths = []
        for index in range(query(handle, 0xFFFFFFFF, None, 0)):
            size = query(handle, index, None, 0)
            buffer = ctypes.create_unicode_buffer(size + 1)
            assert query(handle, index, buffer, len(buffer)) == size
            paths.append(buffer.value)
        return paths
    finally:
        user.CloseClipboard()


@pytest.mark.real_desktop
def test_windows_copy_file_publishes_native_file_list(
    qapp: QApplication, qtbot: QtBot, pdf_factory: PdfFactory
) -> None:
    assert qapp.platformName() == "windows", "CF_HDROP needs a native Qt session"
    path = pdf_factory("Договор №1.pdf")
    window = create_window(qapp, Settings(language="en"))
    qtbot.addWidget(window)
    assert window.open_pdf(path)
    document = window.document
    assert document is not None
    assert document.saved_file is not None
    sharing = window.editing.sharing
    sharing._path = path
    sharing._saved_file = document.saved_file
    try:
        sharing._done(ShareResult(ok=True, copy_file=True))
        assert _clipboard_file_list() == [str(path)]
    finally:
        qapp.clipboard().clear()
