import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import unquote

import pytest

from pdf_signer.core.share import ShareResult, ShareService, TargetId, linux_telegram
from pdf_signer.core.share.linux import LinuxBackend
from pdf_signer.core.share.linux_env import LinuxEnv
from pdf_signer.core.share.runner import LaunchStatus, RunResult

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux share backend")


class Desktop:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.programs: dict[str, str] = {}
        self.mail = RunResult(0, "")
        self.phones = RunResult(0, "")
        self.show = RunResult(0, "")
        self.status = LaunchStatus.STARTED
        self.calls: list[tuple[list[str], float]] = []
        self.launches: list[list[str]] = []
        self.mailer: str | None = None
        env = LinuxEnv(self.programs.get, self.run, self.launch, (root,), root)
        self.service = ShareService(LinuxBackend(env))

    def run(self, argv: Sequence[str], *, timeout: float = 2) -> RunResult:
        self.calls.append((list(argv), timeout))
        if argv[:1] == ["xdg-mime"]:
            return self.mail
        if "--list-available" in argv:
            return self.phones
        return self.show

    def launch(
        self, argv: Sequence[str], *, env: Mapping[str, str] | None = None
    ) -> LaunchStatus:
        self.launches.append(list(argv))
        self.mailer = env.get("MAILER") if env is not None else None
        return self.status

    def handler(self, desktop_id: str, command: str, extra: str = "") -> None:
        entry = self.root / "applications" / desktop_id
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text(f"[Desktop Entry]\nExec={command}\n{extra}", encoding="utf-8")
        self.mail = RunResult(0, desktop_id.replace("/", "-"))

    def ids(self) -> set[str]:
        return {target.id for target in self.service.targets(refresh=True)}


@pytest.fixture
def desktop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Desktop:
    monkeypatch.setattr(linux_telegram, "_SYSTEM_FLATPAK", tmp_path / "system-flatpak")
    return Desktop(tmp_path)


@pytest.mark.parametrize(
    ("handler", "mail"),
    [
        ("", RunResult(0, "")),
        ("", RunResult(1, "")),
        ("", RunResult(None, "")),
        ("", RunResult(0, "missing.desktop")),
        ("firefox %u", RunResult(0, "default.desktop")),
        ("wrapper %u", RunResult(0, "default.desktop")),
        ("wrapper --app=https://mail.example %u", RunResult(0, "default.desktop")),
    ],
)
def test_webmail_and_absent_handler_offer_file_actions(
    desktop: Desktop, handler: str, mail: RunResult
) -> None:
    desktop.programs.update(
        {
            "xdg-email": "/usr/bin/xdg-email",
            "firefox": "/usr/bin/firefox",
            "wrapper": "/usr/bin/wrapper",
        }
    )
    if handler:
        extra = "Categories=WebBrowser;\n" if handler == "wrapper %u" else ""
        desktop.handler("default.desktop", handler, extra)
    desktop.mail = mail
    targets = desktop.service.targets(refresh=True)
    assert [target.id for target in targets] == [
        TargetId.SHOW_IN_FOLDER,
        TargetId.COPY_FILE,
    ]
    assert {target.hint_key for target in targets} == {"share.hint.webmail"}


@pytest.mark.parametrize("client", ["kmail", "evolution"])
@pytest.mark.parametrize("filename", ["plain.pdf", "-Резюме 'a', \"b\" ; $(x).pdf"])
def test_default_mail_uses_xdg_email(
    desktop: Desktop, tmp_path: Path, client: str, filename: str
) -> None:
    desktop.handler(f"kde/{client}.desktop", f"{client} %u", "Categories=Email;\n")
    desktop.programs[client] = f"/usr/bin/{client}"
    assert TargetId.MAIL not in desktop.ids()
    desktop.programs["xdg-email"] = "/usr/bin/xdg-email"
    assert TargetId.MAIL in desktop.ids()
    path = tmp_path / filename
    path.touch()
    assert desktop.service.share(TargetId.MAIL, path).ok
    assert desktop.calls[-1] == (
        ["xdg-mime", "query", "default", "x-scheme-handler/mailto"],
        2,
    )
    assert desktop.launches == [
        ["xdg-email", "--utf8", "--subject", filename, "--attach", str(path)]
    ]
    assert desktop.mailer == f"/usr/bin/{client}"


def test_unverified_attachment_route_offers_webmail_fallback(desktop: Desktop) -> None:
    desktop.programs.update(
        {"xdg-email": "/usr/bin/xdg-email", "mail": "/usr/bin/mail"}
    )
    desktop.handler("mail.desktop", "mail %u", "Categories=Email;\n")
    targets = desktop.service.targets(refresh=True)
    assert [target.id for target in targets] == [
        TargetId.SHOW_IN_FOLDER,
        TargetId.COPY_FILE,
    ]
    assert {target.hint_key for target in targets} == {"share.hint.webmail"}


@pytest.mark.parametrize(
    "prefix",
    [
        ["/usr/bin/thunderbird"],
        ["/snap/bin/thunderbird"],
        ["snap", "run", "thunderbird"],
        ["icedove"],
        ["betterbird"],
        ["/usr/bin/flatpak", "run", "--branch=stable", "org.mozilla.Thunderbird"],
    ],
)
def test_thunderbird_family_uses_the_default_desktop_exec(
    desktop: Desktop, tmp_path: Path, prefix: list[str]
) -> None:
    command = " ".join(prefix)
    if prefix[-1] == "org.mozilla.Thunderbird":
        command = command.replace(
            " run ", " run --file-forwarding --command=thunderbird "
        )
    desktop.handler("default.desktop", f"{command} %u")
    desktop.programs[prefix[0]] = prefix[0]
    name = "-Резюме ',\"; $(x) 100%.pdf"
    path = tmp_path / name
    path.touch()
    assert desktop.service.share(TargetId.MAIL, path).ok
    [argv] = desktop.launches
    assert argv[:-1] == [*prefix, "-compose"]
    subject, attachment = argv[-1].split(",")
    assert unquote(subject.removeprefix("subject=")) == name
    assert attachment == f"attachment='{path.as_uri()}'"
    assert "%27%2C%22" in attachment


def test_telegram_detection_and_argv(desktop: Desktop, tmp_path: Path) -> None:
    path = tmp_path / "-Резюме 'a', \"b\" ; $(x).pdf"
    path.touch()
    assert TargetId.TELEGRAM not in desktop.ids()
    (tmp_path / ".local/share/flatpak/app/org.telegram.desktop").mkdir(parents=True)
    assert TargetId.TELEGRAM not in desktop.ids()
    desktop.programs["flatpak"] = "/usr/bin/flatpak"
    assert desktop.service.share(TargetId.TELEGRAM, path).ok
    for executable in ("/snap/bin/telegram-desktop", "/usr/bin/telegram-desktop"):
        desktop.programs["telegram-desktop"] = executable
        assert desktop.service.share(TargetId.TELEGRAM, path).ok
    assert desktop.launches == [
        [
            "flatpak",
            "run",
            "--file-forwarding",
            "org.telegram.desktop",
            "-sendpath",
            "@@",
            str(path),
            "@@",
        ],
        ["/snap/bin/telegram-desktop", "-sendpath", str(path)],
        ["telegram-desktop", "-sendpath", str(path)],
    ]


def test_phone_uses_only_reachable_valid_device_ids(
    desktop: Desktop, tmp_path: Path
) -> None:
    path = tmp_path / "-Резюме 'a', \"b\" ; $(x).pdf"
    path.touch()
    assert TargetId.PHONE not in desktop.ids()
    desktop.programs["kdeconnect-cli"] = "/usr/bin/kdeconnect-cli"
    assert TargetId.PHONE not in desktop.ids()
    desktop.phones = RunResult(1, "phone1 One")
    assert TargetId.PHONE not in desktop.ids()
    desktop.phones = RunResult(0, "phone1 One\n")
    assert desktop.service.share(TargetId.PHONE, path).ok
    desktop.phones = RunResult(
        0, "phone1 One\nphone2 Резюме\x1b & two\n--bad Invalid\n"
    )
    target = next(
        target
        for target in desktop.service.targets(refresh=True)
        if target.id == TargetId.PHONE
    )
    assert [(choice.id, choice.label) for choice in target.choices] == [
        ("phone1", "One"),
        ("phone2", "Резюме & two"),
    ]
    assert (
        desktop.service.share(TargetId.PHONE, path).error_key
        == "share.error.unavailable"
    )
    assert (
        desktop.service.share(TargetId.PHONE, path, "--bad").error_key
        == "share.error.unavailable"
    )
    assert (
        desktop.service.share(TargetId.PHONE, path, "phone2").notice_key
        == "share.notice.sent"
    )
    assert desktop.calls[-2:] == [
        (["kdeconnect-cli", "--list-available", "--id-name-only"], 2),
        (["kdeconnect-cli", "--device", "phone2", "--share", str(path)], 10),
    ]


@pytest.mark.parametrize(
    ("target_id", "url", "hint"),
    [
        (TargetId.WHATSAPP_WEB, "https://web.whatsapp.com/", "share.hint.whatsapp"),
        (
            TargetId.EVERNOTE_WEB,
            "https://www.evernote.com/client/web",
            "share.hint.evernote",
        ),
        (TargetId.YAHOO_WEB, "https://mail.yahoo.com/", "share.hint.yahoo"),
    ],
)
def test_file_manager_and_web_commands(
    desktop: Desktop, tmp_path: Path, target_id: TargetId, url: str, hint: str
) -> None:
    path = tmp_path / "-Резюме 'a', \"b\" ; $(x).pdf"
    path.touch()
    assert target_id not in desktop.ids()
    desktop.programs.update(
        {"xdg-open": "/usr/bin/xdg-open", "gdbus": "/usr/bin/gdbus"}
    )
    targets = desktop.service.targets(refresh=True)
    assert [target.id for target in targets[:3]] == [
        TargetId.WHATSAPP_WEB,
        TargetId.EVERNOTE_WEB,
        TargetId.YAHOO_WEB,
    ]
    assert any(target.id == target_id and target.hint_key == hint for target in targets)
    assert desktop.service.share(TargetId.SHOW_IN_FOLDER, path).ok
    assert desktop.calls[-1] == (
        [
            "gdbus",
            "call",
            "--session",
            "--timeout",
            "2",
            "--dest",
            "org.freedesktop.FileManager1",
            "--object-path",
            "/org/freedesktop/FileManager1",
            "--method",
            "org.freedesktop.FileManager1.ShowItems",
            f"['{path.as_uri()}']",
            "",
        ],
        4,
    )
    assert not desktop.launches
    *_, reveal_call = desktop.calls
    desktop.show = RunResult(None, "")
    result = desktop.service.share(target_id, path)
    assert result == ShareResult(ok=True, copy_file=True, notice_key=hint)
    assert desktop.calls[-1:] == [reveal_call]
    assert desktop.launches == [
        ["xdg-open", url],
        ["xdg-open", str(path.parent)],
    ]
    desktop.status = LaunchStatus.FAILED
    desktop.calls.clear()
    desktop.launches.clear()
    result = desktop.service.share(target_id, path)
    assert result.error_key == "share.error.failed"
    assert not result.copy_file
    assert reveal_call not in desktop.calls
    assert desktop.launches == [["xdg-open", url]]
    del desktop.programs["xdg-open"]
    assert desktop.service.share(target_id, path).error_key == "share.error.unavailable"
    assert desktop.launches == [["xdg-open", url]]
