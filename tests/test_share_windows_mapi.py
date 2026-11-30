import codecs
import ctypes
import sys
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from pdf_signer.core.share import windows_mapi
from pdf_signer.core.share.windows_mapi import MapiFileDescW, MapiMessage

if TYPE_CHECKING:
    from _ctypes import _CArgObject


def test_mapi_structures_match_the_windows_abi() -> None:
    pointer_size = ctypes.sizeof(ctypes.c_void_p)
    assert [field[0] for field in MapiMessage._fields_] == [
        "ulReserved",
        "lpszSubject",
        "lpszNoteText",
        "lpszMessageType",
        "lpszDateReceived",
        "lpszConversationID",
        "flFlags",
        "lpOriginator",
        "nRecipCount",
        "lpRecips",
        "nFileCount",
        "lpFiles",
    ]
    assert [field[0] for field in MapiFileDescW._fields_] == [
        "ulReserved",
        "flFlags",
        "nPosition",
        "lpszPathName",
        "lpszFileName",
        "lpFileType",
    ]
    assert ctypes.sizeof(MapiMessage) == 12 * pointer_size
    assert ctypes.sizeof(MapiFileDescW) == (40 if pointer_size == 8 else 24)
    assert MapiFileDescW.lpszPathName.offset == (16 if pointer_size == 8 else 12)


@pytest.mark.parametrize(("mapi_result", "exit_code"), [(0, 0), (1, 0), (2, 1)])
def test_mapi_compose_passes_unicode_subject_and_attachment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mapi_result: int, exit_code: int
) -> None:
    path = tmp_path / "Договор №1 ' $(calc) ` ; & %PATH%.pdf"
    path.write_bytes(b"saved file")

    def send(
        session: int, parent: int, address: _CArgObject, flags: int, reserved: int
    ) -> int:
        assert (session, parent, flags, reserved) == (0, 0, 0x9, 0)
        message = ctypes.cast(address, ctypes.POINTER(MapiMessage)).contents
        assert message.lpszSubject == path.name
        assert message.lpszNoteText is None
        assert message.nRecipCount == 0
        assert message.lpRecips is None
        assert message.nFileCount == 1
        attachment = message.lpFiles.contents
        assert attachment.lpszPathName == str(path)
        assert attachment.lpszFileName == path.name
        assert attachment.nPosition == 0xFFFFFFFF
        return mapi_result

    monkeypatch.setattr(windows_mapi, "lookup", lambda _name: codecs.lookup("utf-8"))
    monkeypatch.setattr(windows_mapi, "_load_send_mail", lambda: send)
    assert windows_mapi.main([str(path)]) == exit_code
    assert path.read_bytes() == b"saved file"


def test_invalid_helper_arguments_do_not_load_mapi(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected_load() -> None:
        pytest.fail("MAPI loaded with invalid arguments")

    monkeypatch.setattr(windows_mapi, "_load_send_mail", unexpected_load)
    for argv in (
        [],
        ["relative.pdf"],
        [str(tmp_path / "missing.pdf")],
        [str(tmp_path)],
        ["--probe", "extra"],
    ):
        assert windows_mapi.main(argv) == 2


@pytest.mark.parametrize(
    ("relative_path", "flags", "exit_code"),
    [("Résumé.pdf", 0x9, 0), ("Договор/saved.pdf", 0x40009, 1)],
)
def test_ansi_provider_only_receives_lossless_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    relative_path: str,
    flags: int,
    exit_code: int,
) -> None:
    path = tmp_path / relative_path
    path.parent.mkdir(exist_ok=True)
    path.touch()
    monkeypatch.setattr(windows_mapi, "lookup", lambda _name: codecs.lookup("cp1252"))
    send = Mock(side_effect=lambda *args: 27 if args[3] & 0x40000 else 0)
    monkeypatch.setattr(windows_mapi, "_load_send_mail", lambda: send)
    assert windows_mapi.main([str(path)]) == exit_code
    send.assert_called_once()
    assert send.call_args.args[3] == flags


def test_probe_never_calls_mapi_and_reports_missing_export(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_send(*_args: object) -> int:
        pytest.fail("Probe must never invoke MAPISendMailW")

    monkeypatch.setattr(windows_mapi, "_load_send_mail", lambda: unexpected_send)
    assert windows_mapi.main(["--probe"]) == 0
    monkeypatch.setattr(windows_mapi, "_load_send_mail", lambda: None)
    assert windows_mapi.main(["--probe"]) == 3


def test_probe_loads_only_the_absolute_system_dll(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dll = Mock()
    load = Mock(return_value=dll)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(ctypes, "WinDLL", load, raising=False)
    monkeypatch.setenv("SYSTEMROOT", str(tmp_path))
    assert windows_mapi.main(["--probe"]) == 0
    load.assert_called_once_with(str(tmp_path / "System32" / "mapi32.dll"))
    dll.MAPISendMailW.assert_not_called()
    del dll.MAPISendMailW
    assert windows_mapi.main(["--probe"]) == 3
    load.side_effect = OSError
    assert windows_mapi.main(["--probe"]) == 3
    load.reset_mock()
    monkeypatch.setenv("SYSTEMROOT", "relative")
    assert windows_mapi.main(["--probe"]) == 3
    load.assert_not_called()
