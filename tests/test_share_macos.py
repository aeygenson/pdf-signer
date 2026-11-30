import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from queue import Queue
from threading import current_thread, main_thread
from types import ModuleType
from unittest.mock import Mock

import pytest

from pdf_signer.core.platform import HostOs, system_probe
from pdf_signer.core.share import (
    ShareResult,
    ShareService,
    TargetId,
    backends,
    host_env,
    macos_bridge,
)
from pdf_signer.core.share.macos import MacBackend
from pdf_signer.core.share.runner import LaunchStatus, run

_UGLY = "Резюме 'a' \"b\" $(touch x) `echo x`; draft.pdf"


class NativeError(Exception):
    pass


@pytest.fixture
def desktop(tmp_path: Path) -> host_env.HostEnv:
    probe = replace(
        system_probe(),
        os=HostOs.MACOS,
        home=tmp_path,
        is_dir={
            Path("/Applications/Telegram.app"),
            tmp_path / "Applications/Telegram.app",
            tmp_path / "Applications/WhatsApp.app",
        }.__contains__,
    )
    return host_env.HostEnv(
        probe, run, Mock(return_value=LaunchStatus.STARTED), Mock(return_value=True), ""
    )


@pytest.fixture
def native_bridge() -> Mock:
    return Mock(
        spec=macos_bridge.MacBridge,
        default_mail_bundle=Mock(return_value="com.apple.mail"),
        mail_usable=Mock(return_value=True),
        services=Mock(return_value=[macos_bridge.ShareService("Messages", "Messages")]),
        perform=Mock(return_value=True),
    )


@pytest.mark.parametrize(
    ("bundle", "usable", "shows_mail"),
    [
        (None, True, True),
        ("com.apple.mail", True, True),
        ("com.apple.mail", False, False),
        ("org.mozilla.thunderbird", True, False),
    ],
)
def test_macos_discovers_targets_for_the_saved_path(
    desktop: host_env.HostEnv,
    native_bridge: Mock,
    tmp_path: Path,
    bundle: str | None,
    *,
    usable: bool,
    shows_mail: bool,
) -> None:
    path = tmp_path / _UGLY
    native_bridge.default_mail_bundle.return_value = bundle
    native_bridge.mail_usable.return_value = usable
    service = ShareService(MacBackend(desktop, native_bridge))
    targets = service.targets(path=path)
    expected = [
        TargetId.SHARE_SHEET,
        TargetId.TELEGRAM,
        TargetId.WHATSAPP,
        TargetId.WHATSAPP_WEB,
        TargetId.EVERNOTE_WEB,
        TargetId.YAHOO_WEB,
        TargetId.SHOW_IN_FOLDER,
        TargetId.COPY_FILE,
    ]
    if shows_mail:
        expected.insert(0, TargetId.MAIL)
    assert [target.id for target in targets] == expected
    assert [target.hint_key for target in targets[-2:]] == [
        None if shows_mail else "share.hint.webmail"
    ] * 2
    native_bridge.services.assert_called_once_with(path)


def test_macos_selection_without_pyobjc(
    desktop: host_env.HostEnv, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    load = Mock(side_effect=ImportError)
    monkeypatch.setattr(macos_bridge, "import_module", load)
    backend = backends.default_backend(desktop.probe)
    assert isinstance(backend, MacBackend)
    ids = {target.id for target in ShareService(backend).targets(path=tmp_path / _UGLY)}
    assert {TargetId.MAIL, TargetId.SHARE_SHEET}.isdisjoint(ids)
    assert {TargetId.SHOW_IN_FOLDER, TargetId.COPY_FILE, TargetId.YAHOO_WEB} <= ids
    load.assert_called_once_with("objc")


def test_macos_mail_subject_and_sheet_dispatch(
    desktop: host_env.HostEnv, native_bridge: Mock, tmp_path: Path
) -> None:
    path = tmp_path / _UGLY
    backend = MacBackend(desktop, native_bridge)
    backend.targets(path)
    assert backend.share(TargetId.MAIL, path, None).ok
    native_bridge.perform.assert_called_once_with(
        macos_bridge.MAIL_SERVICE, path, path.name
    )
    native_bridge.perform.reset_mock()
    missing_choice = backend.share(TargetId.SHARE_SHEET, path, None)
    assert missing_choice.error_key == "share.error.unavailable"
    native_bridge.perform.assert_not_called()
    assert backend.share(TargetId.SHARE_SHEET, path, "Messages").ok
    native_bridge.perform.assert_called_once_with("Messages", path, None)
    native_bridge.services.return_value = [
        macos_bridge.ShareService("AirDrop", "AirDrop")
    ]
    backend.targets(path)
    assert backend.share(TargetId.SHARE_SHEET, path, "Messages").error_key == (
        "share.error.unavailable"
    )
    assert backend.share("missing", path, None).error_key == "share.error.unavailable"
    native_bridge.perform.return_value = False
    assert backend.share(TargetId.MAIL, path, None).error_key == "share.error.failed"


def test_macos_reveal_apps_and_yahoo_use_separate_arguments(
    desktop: host_env.HostEnv, tmp_path: Path
) -> None:
    path = tmp_path / _UGLY
    launch = desktop.launch
    browser = desktop.open_url
    assert isinstance(launch, Mock)
    assert isinstance(browser, Mock)
    backend = MacBackend(desktop, None)
    backend.targets(path)
    for target, args in (
        (TargetId.TELEGRAM, ["-a", str(Path("/Applications/Telegram.app"))]),
        (TargetId.WHATSAPP, ["-a", str(tmp_path / "Applications/WhatsApp.app")]),
        (TargetId.SHOW_IN_FOLDER, ["-R"]),
    ):
        assert backend.share(target, path, None).ok
        launch.assert_called_once_with(["/usr/bin/open", *args, "--", str(path)])
        launch.reset_mock()
    assert backend.share(TargetId.YAHOO_WEB, path, None) == ShareResult(
        ok=True, copy_file=True, notice_key="share.hint.yahoo"
    )
    browser.assert_called_once_with("https://mail.yahoo.com/")
    launch.assert_called_once_with(["/usr/bin/open", "-R", "--", str(path)])
    launch.return_value = LaunchStatus.FAILED
    assert (
        backend.share(TargetId.TELEGRAM, path, None).error_key == "share.error.failed"
    )
    assert (
        backend.share(TargetId.SHOW_IN_FOLDER, path, None).error_key
        == "share.error.failed"
    )
    assert backend.share(TargetId.YAHOO_WEB, path, None).copy_file
    browser.return_value = False
    assert (
        backend.share(TargetId.YAHOO_WEB, path, None).error_key == "share.error.failed"
    )


def test_macos_open_url_uses_system_open(monkeypatch: pytest.MonkeyPatch) -> None:
    launch = Mock(return_value=LaunchStatus.STARTED)
    with monkeypatch.context() as patch:
        patch.setattr(sys, "platform", "darwin")
        patch.setattr(host_env, "launch", launch)
        opened = host_env._open_url("https://mail.yahoo.com/")
    assert opened
    launch.assert_called_once_with(["/usr/bin/open", "https://mail.yahoo.com/"])


@pytest.fixture
def cocoa(monkeypatch: pytest.MonkeyPatch) -> tuple[Mock, Queue[Callable[[], None]]]:
    callbacks: Queue[Callable[[], None]] = Queue()
    factory = Mock()
    appkit = ModuleType("AppKit")
    vars(appkit).update(
        NSURL=Mock(fileURLWithPath_=Mock(side_effect=Path)), NSSharingService=factory
    )
    helper = ModuleType("PyObjCTools.AppHelper")
    vars(helper)["callAfter"] = callbacks.put
    objc = ModuleType("objc")
    vars(objc)["error"] = NativeError
    modules = {"objc": objc, "AppKit": appkit, helper.__name__: helper}
    monkeypatch.setattr(macos_bridge, "import_module", modules.__getitem__)
    return factory, callbacks


def test_cocoa_mail_runs_on_main_thread_and_receives_a_file_url(
    cocoa: tuple[Mock, Queue[Callable[[], None]]], tmp_path: Path
) -> None:
    factory, callbacks = cocoa
    path = tmp_path / _UGLY

    def perform(items: list[Path]) -> None:
        assert items == [path]
        assert current_thread() is main_thread()

    service = factory.sharingServiceNamed_.return_value
    service.performWithItems_.side_effect = perform
    bridge = macos_bridge.system_bridge()
    assert bridge is not None
    with ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(bridge.perform, macos_bridge.MAIL_SERVICE, path, path.name)
        callbacks.get(timeout=3)()
        assert job.result(timeout=3)
    service.setSubject_.assert_called_once_with(path.name)
    service.performWithItems_.assert_called_once_with([path])
    service.performWithItems_.side_effect = RuntimeError(str(path))
    assert not bridge.perform(macos_bridge.MAIL_SERVICE, path, path.name)


def test_cocoa_timeout_prevents_late_perform(
    cocoa: tuple[Mock, Queue[Callable[[], None]]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory, callbacks = cocoa
    monkeypatch.setattr(macos_bridge, "_DISPATCH_TIMEOUT", 0.01)
    bridge = macos_bridge.system_bridge()
    assert bridge is not None
    path = tmp_path / _UGLY
    with ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(bridge.perform, macos_bridge.MAIL_SERVICE, path, path.name)
        assert not job.result(timeout=3)
    callbacks.get_nowait()()
    factory.sharingServiceNamed_.assert_not_called()


@pytest.mark.parametrize("refresh_menu", [False, True])
def test_cocoa_share_choice_cannot_switch_to_a_same_title_service(
    cocoa: tuple[Mock, Queue[Callable[[], None]]],
    desktop: host_env.HostEnv,
    tmp_path: Path,
    *,
    refresh_menu: bool,
) -> None:
    factory, _ = cocoa
    chosen = Mock(title=Mock(return_value="Upload"))
    other = Mock(title=Mock(return_value="Upload"))
    factory.sharingServicesForItems_.return_value = [chosen, other]
    bridge = macos_bridge.system_bridge()
    assert bridge is not None
    service = ShareService(MacBackend(desktop, bridge))
    path = tmp_path / (_UGLY.replace('"', "") if sys.platform == "win32" else _UGLY)
    path.write_bytes(b"%PDF-1.7")
    targets = service.targets(path=path)
    sheet = next(target for target in targets if target.id == TargetId.SHARE_SHEET)
    factory.sharingServicesForItems_.return_value = [other, chosen]
    if refresh_menu:
        service.targets(refresh=True, path=path)
    result = service.share(TargetId.SHARE_SHEET, path, sheet.choices[0].id)
    other.performWithItems_.assert_not_called()
    if refresh_menu:
        assert result.error_key == "share.error.unavailable"
        chosen.performWithItems_.assert_not_called()
    else:
        assert result.ok
        chosen.performWithItems_.assert_called_once_with([path.resolve()])


def test_cocoa_deduplicates_and_falls_back_to_usable_named_services(
    cocoa: tuple[Mock, Queue[Callable[[], None]]], tmp_path: Path
) -> None:
    factory, _ = cocoa
    path = tmp_path / _UGLY
    service = Mock(title=Mock(return_value="Messages"))
    factory.sharingServicesForItems_.return_value = [service, service]
    bridge = macos_bridge.system_bridge()
    assert bridge is not None
    first, second = bridge.services(path)
    assert (first.title, second.title) == ("Messages", "Messages (2)")
    assert first.id != second.id
    assert bridge.perform(second.id, path, None)
    factory.sharingServicesForItems_.side_effect = NativeError
    unavailable = Mock(canPerformWithItems_=Mock(return_value=False))
    factory.sharingServiceNamed_.side_effect = [None, service, unavailable]
    (fallback,) = bridge.services(path)
    assert fallback.title == "Messages"
    factory.sharingServicesForItems_.assert_called_with([path])
    assert not bridge.perform(second.id, path, None)
