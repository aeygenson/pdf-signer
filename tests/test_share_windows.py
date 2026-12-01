import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from pdf_signer.core.platform import HostOs, Probe
from pdf_signer.core.share import ShareService, TargetId
from pdf_signer.core.share.backends import default_backend
from pdf_signer.core.share.host_env import HostEnv
from pdf_signer.core.share.linux import LinuxBackend
from pdf_signer.core.share.macos import MacBackend
from pdf_signer.core.share.runner import LaunchStatus, run
from pdf_signer.core.share.windows import WindowsBackend
from pdf_signer.core.share.windows_apps import telegram_exe
from pdf_signer.core.share.windows_mail import mapi_client

_MAIL = r"Software\Clients\Mail"
_TG = r"Software\Classes\tg\shell\open\command"
_WA = r"Software\Classes\whatsapp\shell\open\command"


class Desktop:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.values: dict[tuple[str, str, str], str] = {}
        self.launch = Mock(return_value=LaunchStatus.STARTED)
        self.open_url = Mock(return_value=True)
        self.probe = Probe(
            HostOs.WINDOWS,
            {"SYSTEMROOT": str(root), "APPDATA": str(root)},
            root,
            lambda _name: None,
            Path.is_file,
            Path.is_dir,
            self.registry,
        )
        self.backend = WindowsBackend(
            HostEnv(self.probe, run, self.launch, self.open_url, sys.executable)
        )

    def registry(self, hive: str, key: str, name: str) -> str | None:
        return self.values.get((hive, key, name))

    def register_apps(self) -> Path:
        self.values["HKCU", _MAIL, ""] = "Mail"
        self.values["HKLM", _MAIL + r"\Mail", "DLLPath"] = r"%SystemRoot%/Mail.dll"
        (self.root / "Mail.dll").touch()
        self.values["HKLM", _WA, ""] = "registered"
        exe = self.root / "Telegram.exe"
        exe.touch()
        self.values["HKCU", _TG, ""] = f'"{exe}" -- "%1"'
        return exe


@pytest.fixture
def desktop(tmp_path: Path) -> Desktop:
    (tmp_path / "explorer.exe").touch()
    return Desktop(tmp_path)


@pytest.mark.parametrize(
    ("platform", "backend_type"),
    [
        ("linux", LinuxBackend),
        ("win32", WindowsBackend),
        ("darwin", MacBackend),
        ("freebsd", type(None)),
    ],
)
def test_default_backend_selection(
    platform: str, backend_type: type[object], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "platform", platform)
    assert isinstance(default_backend(), backend_type)
    assert isinstance(ShareService()._backend, backend_type)


def test_mapi_registry_precedence(desktop: Desktop) -> None:
    desktop.register_apps()
    probe, values = desktop.probe, desktop.values
    assert mapi_client(probe)
    values["HKLM", _MAIL, ""] = "Mail"
    values["HKLM", _MAIL + r"\Mail", "DLLPathEx"] = r"%SYSTEMROOT%/missing.dll"
    assert mapi_client(probe)
    (desktop.root / "missing.dll").touch()
    dll_path = values.pop(("HKLM", _MAIL + r"\Mail", "DLLPath"))
    targets = ShareService(desktop.backend).targets()
    assert TargetId.MAIL not in {target.id for target in targets}
    assert [target.hint_key for target in targets[-2:]] == ["share.hint.webmail"] * 2
    values["HKLM", _MAIL + r"\Mail", "DLLPath"] = dll_path
    for invalid in (r"bad\name", "bad/name", "Unregistered"):
        values["HKCU", _MAIL, ""] = invalid
        assert not mapi_client(probe)
    del values["HKCU", _MAIL, ""]
    assert mapi_client(probe)


def test_service_refreshes_available_apps_and_webmail_hint(desktop: Desktop) -> None:
    service = ShareService(desktop.backend)
    targets = service.targets()
    assert [target.id for target in targets] == [
        TargetId.WHATSAPP_WEB,
        TargetId.EVERNOTE_WEB,
        TargetId.YAHOO_WEB,
        TargetId.SHOW_IN_FOLDER,
        TargetId.COPY_FILE,
    ]
    assert [target.hint_key for target in targets[-2:]] == ["share.hint.webmail"] * 2
    desktop.register_apps()
    targets = service.targets(refresh=True)
    assert [target.id for target in targets] == [
        TargetId.MAIL,
        TargetId.TELEGRAM,
        TargetId.WHATSAPP,
        TargetId.WHATSAPP_WEB,
        TargetId.EVERNOTE_WEB,
        TargetId.YAHOO_WEB,
        TargetId.SHOW_IN_FOLDER,
        TargetId.COPY_FILE,
    ]
    assert all(target.hint_key is None for target in targets[-2:])
    desktop.values.clear()
    path = desktop.root / "saved.pdf"
    path.touch()
    assert service.share(TargetId.MAIL, path).error_key == "share.error.unavailable"
    desktop.launch.assert_not_called()


@pytest.mark.parametrize(
    "name", ["evil.exe", "Telegram.exe.bat", "Telegram.exe", "relative/Telegram.exe"]
)
def test_telegram_rejects_wrong_basename_directory_or_relative_path(
    desktop: Desktop, name: str
) -> None:
    candidate = desktop.root / name
    candidate.parent.mkdir(exist_ok=True)
    if name == "Telegram.exe":
        candidate.mkdir()
    else:
        candidate.touch()
    registered = name if name.startswith("relative/") else str(candidate)
    desktop.values["HKCU", _TG, ""] = f'"{registered}" "%1"'
    assert telegram_exe(desktop.probe) is None


def test_telegram_ignores_unquoted_command_and_uses_appdata(desktop: Desktop) -> None:
    exe = desktop.register_apps()
    assert telegram_exe(desktop.probe) == exe
    desktop.values["HKCU", _TG, ""] = f"{exe} %1"
    assert telegram_exe(desktop.probe) is None
    fallback = desktop.root / "Telegram Desktop" / "Telegram.exe"
    fallback.parent.mkdir()
    fallback.touch()
    assert telegram_exe(desktop.probe) == fallback


@pytest.mark.parametrize(
    "filename",
    ["-Договор №1 ' \" $(calc) ` ; & %PATH%.pdf", "a" * 290 + ".pdf"],
    ids=["shell-metacharacters", "long-filename"],
)
def test_windows_launch_argv_keeps_the_path_in_one_element(
    desktop: Desktop, filename: str
) -> None:
    telegram = desktop.register_apps()
    backend = desktop.backend
    backend.targets()
    path = (desktop.root / filename).absolute()
    for target, argv, kwargs in (
        (
            TargetId.MAIL,
            [sys.executable, "-I", "-m", "pdf_signer.core.share.windows_mapi"],
            {},
        ),
        (TargetId.TELEGRAM, [str(telegram), "-sendpath"], {}),
        (
            TargetId.SHOW_IN_FOLDER,
            [str(desktop.root / "explorer.exe"), "/select,"],
            {"ignore_exit_code": True},
        ),
    ):
        assert backend.share(target, path, None).ok
        desktop.launch.assert_called_once_with([*argv, str(path)], **kwargs)
        desktop.launch.reset_mock()


@pytest.mark.parametrize(
    ("target", "url", "hint"),
    [
        (TargetId.WHATSAPP, "whatsapp:", "share.hint.whatsapp_app"),
        (TargetId.WHATSAPP_WEB, "https://web.whatsapp.com/", "share.hint.whatsapp"),
        (
            TargetId.EVERNOTE_WEB,
            "https://www.evernote.com/client/web",
            "share.hint.evernote",
        ),
        (TargetId.YAHOO_WEB, "https://mail.yahoo.com/", "share.hint.yahoo"),
    ],
)
def test_url_targets_open_fixed_url_reveal_and_copy(
    desktop: Desktop, target: TargetId, url: str, hint: str
) -> None:
    desktop.register_apps()
    backend = desktop.backend
    backend.targets()
    path = desktop.root / "a ; b.pdf"
    result = backend.share(target, path, None)
    assert result.ok
    assert result.copy_file
    assert result.notice_key == hint
    desktop.open_url.assert_called_once_with(url)
    desktop.launch.assert_called_once_with(
        [str(desktop.root / "explorer.exe"), "/select,", str(path)],
        ignore_exit_code=True,
    )
    desktop.launch.reset_mock()
    desktop.open_url.return_value = False
    assert backend.share(target, path, None).error_key == "share.error.failed"
    desktop.launch.assert_not_called()


@pytest.mark.parametrize("status", [LaunchStatus.FAILED, LaunchStatus.NOT_FOUND])
def test_launch_failure_mapping(desktop: Desktop, status: LaunchStatus) -> None:
    desktop.register_apps()
    desktop.backend.targets()
    desktop.launch.return_value = status
    path = desktop.root / "saved.pdf"
    for target in (TargetId.MAIL, TargetId.TELEGRAM, TargetId.SHOW_IN_FOLDER):
        assert (
            desktop.backend.share(target, path, None).error_key == "share.error.failed"
        )
    result = desktop.backend.share(TargetId.EVERNOTE_WEB, path, None)
    assert result.ok
    assert result.copy_file


def test_unavailable_targets_and_missing_explorer(desktop: Desktop) -> None:
    desktop.backend.targets()
    path = desktop.root / "saved.pdf"
    for target in (TargetId.MAIL, TargetId.TELEGRAM, TargetId.WHATSAPP, "system_share"):
        assert (
            desktop.backend.share(target, path, None).error_key
            == "share.error.unavailable"
        )
    (desktop.root / "explorer.exe").unlink()
    assert (
        desktop.backend.share(TargetId.SHOW_IN_FOLDER, path, None).error_key
        == "share.error.failed"
    )
    desktop.launch.assert_not_called()
    desktop.open_url.assert_not_called()


@pytest.mark.parametrize("name", [r"Vendor\Client", "Vendor/Client", r"..\Mail"])
def test_registry_name_with_separator_is_rejected_even_if_dll_resolves(
    desktop: Desktop, name: str
) -> None:
    (desktop.root / "Mail.dll").touch()
    desktop.values["HKCU", _MAIL, ""] = name
    desktop.values["HKLM", rf"{_MAIL}\{name}", "DLLPath"] = "%SystemRoot%/Mail.dll"
    assert not mapi_client(desktop.probe)
