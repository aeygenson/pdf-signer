"""Compose a message with one attachment through Unicode Simple MAPI."""

import ctypes
import os
import sys
from codecs import lookup
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Final, cast

if TYPE_CHECKING:
    from _ctypes import _CArgObject

MAPI_LOGON_UI: Final = 0x1
MAPI_DIALOG: Final = 0x8
MAPI_FORCE_UNICODE: Final = 0x00040000
SUCCESS_SUCCESS: Final = 0
MAPI_E_USER_ABORT: Final = 1
_NO_ATTACHMENT_POSITION: Final = 0xFFFFFFFF


class MapiFileDescW(ctypes.Structure):
    """Match the native Unicode attachment descriptor."""

    _fields_ = [
        ("ulReserved", ctypes.c_uint32),
        ("flFlags", ctypes.c_uint32),
        ("nPosition", ctypes.c_uint32),
        ("lpszPathName", ctypes.c_wchar_p),
        ("lpszFileName", ctypes.c_wchar_p),
        ("lpFileType", ctypes.c_void_p),
    ]


class MapiMessage(ctypes.Structure):
    """Match the native MapiMessageW layout."""

    _fields_ = [
        ("ulReserved", ctypes.c_uint32),
        ("lpszSubject", ctypes.c_wchar_p),
        ("lpszNoteText", ctypes.c_wchar_p),
        ("lpszMessageType", ctypes.c_wchar_p),
        ("lpszDateReceived", ctypes.c_wchar_p),
        ("lpszConversationID", ctypes.c_wchar_p),
        ("flFlags", ctypes.c_uint32),
        ("lpOriginator", ctypes.c_void_p),
        ("nRecipCount", ctypes.c_uint32),
        ("lpRecips", ctypes.c_void_p),
        ("nFileCount", ctypes.c_uint32),
        ("lpFiles", ctypes.POINTER(MapiFileDescW)),
    ]


type SendMail = Callable[[int, int, _CArgObject, int, int], int]


def _load_send_mail() -> SendMail | None:
    if sys.platform == "win32":
        root = Path(os.environ.get("SYSTEMROOT", ""))
        if not root.is_absolute():
            return None
        try:
            dll = ctypes.WinDLL(str(root / "System32" / "mapi32.dll"))
            send = dll.MAPISendMailW
        except OSError, AttributeError:
            # The helper reports a missing system DLL or export by exit status.
            return None
        send.argtypes = [
            ctypes.c_size_t,
            ctypes.c_size_t,
            ctypes.POINTER(MapiMessage),
            ctypes.c_uint32,
            ctypes.c_uint32,
        ]
        send.restype = ctypes.c_uint32
        return cast("SendMail", send)
    return None


def _ansi_roundtrips(path: str) -> bool:
    try:
        encoding = lookup("mbcs").name
        return path.encode(encoding).decode(encoding) == path
    except LookupError, UnicodeError:
        return False


def _compose(send: SendMail, path: Path) -> int:
    filename = str(path)
    flags = MAPI_LOGON_UI | MAPI_DIALOG
    # The system stub can dispatch to an ANSI-only provider.
    if not _ansi_roundtrips(filename):
        flags |= MAPI_FORCE_UNICODE
    attachment = MapiFileDescW(
        nPosition=_NO_ATTACHMENT_POSITION,
        lpszPathName=filename,
        lpszFileName=path.name,
    )
    message = MapiMessage(
        lpszSubject=path.name, nFileCount=1, lpFiles=ctypes.pointer(attachment)
    )
    result = send(0, 0, ctypes.byref(message), flags, 0)
    return 0 if result in (SUCCESS_SUCCESS, MAPI_E_USER_ABORT) else 1


def main(argv: Sequence[str]) -> int:
    """Validate one path and compose, or check the export with --probe."""
    match argv:
        case ["--probe"]:
            path = None
        case [argument]:
            path = Path(argument)
            if not path.is_absolute() or not path.is_file():
                return 2
        case _:
            return 2
    send = _load_send_mail()
    if send is None:
        return 3
    return 0 if path is None else _compose(send, path)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
