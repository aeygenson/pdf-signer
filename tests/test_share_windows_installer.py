import ctypes
import sys
from unittest.mock import Mock

import pytest
from test_share_windows import Desktop
from test_share_windows import desktop as desktop

from pdf_signer.core.share import ShareService, TargetId

_MAIL = r"Software\Clients\Mail"


@pytest.mark.parametrize(
    ("status", "locate_status", "file_exists", "mail_available"),
    [
        (0, -1, True, True),
        (1607, -1, True, False),
        (0, -1, False, False),
        (1607, 3, True, True),
    ],
)
def test_installer_registered_mapi_client(
    desktop: Desktop,
    monkeypatch: pytest.MonkeyPatch,
    status: int,
    locate_status: int,
    *,
    file_exists: bool,
    mail_available: bool,
) -> None:
    component = "{FF1D0740-D227-11D1-A4B0-006008AF820E}"
    desktop.values["HKCU", _MAIL, ""] = "Microsoft Outlook"
    desktop.values["HKLM", _MAIL + r"\Microsoft Outlook", "MSIComponentID"] = component
    provider = desktop.root / "Почта Outlook.dll"
    if file_exists:
        provider.touch()

    def enumerate_qualifier(
        _component: str,
        index: int,
        qualifier: ctypes.Array[ctypes.c_wchar],
        *_args: object,
    ) -> int:
        if index:
            return 259
        qualifier.value = "1033"
        return 0

    def provide(
        _component: str,
        _qualifier: str,
        _mode: int,
        path: ctypes.Array[ctypes.c_wchar],
        _length: object,
    ) -> int:
        path.value = str(provider)
        return status

    def locate(
        _component: str, path: ctypes.Array[ctypes.c_wchar], _length: object
    ) -> int:
        path.value = str(provider)
        return locate_status

    installer = Mock()
    installer.MsiEnumComponentQualifiersW.side_effect = enumerate_qualifier
    installer.MsiProvideQualifiedComponentW.side_effect = provide
    installer.MsiLocateComponentW.side_effect = locate
    load = Mock(return_value=installer)
    with monkeypatch.context() as patch:
        patch.setattr(sys, "platform", "win32")
        patch.setattr(ctypes, "WinDLL", load, raising=False)
        targets = ShareService(desktop.backend).targets()

    assert (TargetId.MAIL in {target.id for target in targets}) == mail_available
    hint = None if mail_available else "share.hint.webmail"
    assert [target.hint_key for target in targets[-2:]] == [hint, hint]
    load.assert_called_once_with(str(desktop.root / "System32" / "msi.dll"))
    assert installer.MsiProvideQualifiedComponentW.call_args.args[:3] == (
        component,
        "1033",
        -2,
    )


def test_new_outlook_without_mapi_uses_webmail_actions(desktop: Desktop) -> None:
    desktop.register_apps()
    desktop.values["HKLM", _MAIL, ""] = "Mail"
    desktop.values["HKCU", _MAIL, ""] = "Outlook (new)"
    key = _MAIL + r"\Outlook (new)\shell\open\command"
    desktop.values["HKLM", key, ""] = "olk.exe"
    targets = ShareService(desktop.backend).targets()
    assert TargetId.MAIL not in {target.id for target in targets}
    assert [target.id for target in targets[-2:]] == [
        TargetId.SHOW_IN_FOLDER,
        TargetId.COPY_FILE,
    ]
    assert [target.hint_key for target in targets[-2:]] == ["share.hint.webmail"] * 2
