from dataclasses import replace
from pathlib import Path
from threading import Event

import pytest

from pdf_signer.core.converter_find import find_converters
from pdf_signer.core.office import word_macos
from pdf_signer.core.platform import HostOs, Probe


def test_word_windows_requires_registry_executable_and_system_powershell(
    tmp_path: Path,
) -> None:
    system = tmp_path / "System32"
    powershell = system / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    word = tmp_path / "Office" / "WINWORD.EXE"
    lo = tmp_path / "LibreOffice" / "program" / "soffice.exe"
    registry = {r"SOFTWARE\Classes\Word.Application\CLSID": "{word}"}
    files = {powershell, lo}
    probe = Probe(
        HostOs.WINDOWS,
        {"SYSTEMROOT": str(tmp_path), "PROGRAMFILES": str(tmp_path)},
        tmp_path,
        pytest.fail,
        files.__contains__,
        Path.is_dir,
        lambda _hive, key, _name: registry.get(key),
    )

    assert [c.name for c in find_converters(".docx", probe=probe)] == ["libreoffice"]
    registry[r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Winword.exe"] = str(
        word
    )
    assert [c.name for c in find_converters(".docx", probe=probe)] == ["libreoffice"]
    files.add(word)
    assert [c.name for c in find_converters(".docm", probe=probe)] == [
        "word",
        "libreoffice",
    ]
    assert [c.name for c in find_converters(".rtf", probe=probe)] == ["libreoffice"]
    assert [c.name for c in find_converters(".dot", probe=probe)] == ["libreoffice"]
    files.remove(powershell)
    assert [c.name for c in find_converters(".docx", probe=probe)] == ["libreoffice"]


@pytest.fixture
def mac_probe(tmp_path: Path) -> Probe:
    applications = tmp_path / "Applications"
    files = {
        Path("/usr/bin/osascript"),
        applications / "LibreOffice.app" / "Contents" / "MacOS" / "soffice",
    }
    dirs = {applications / "Microsoft Word.app", Path("/System/Applications/Pages.app")}
    return Probe(
        HostOs.MACOS,
        {},
        tmp_path,
        pytest.fail,
        files.__contains__,
        dirs.__contains__,
        lambda *_args: None,
    )


def test_mac_detection_filters_formats_and_session_health(
    mac_probe: Probe, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert [c.name for c in find_converters(".DOCX", probe=mac_probe)] == [
        "word",
        "pages",
        "libreoffice",
    ]
    for suffix in (".doc", ".rtf"):
        assert [c.name for c in find_converters(suffix, probe=mac_probe)] == [
            "pages",
            "libreoffice",
        ]
    assert [c.name for c in find_converters(".odt", probe=mac_probe)] == ["libreoffice"]
    assert [c.name for c in find_converters(".dot", probe=mac_probe)] == ["libreoffice"]
    assert [
        c.name
        for c in find_converters(
            ".docx",
            probe=replace(mac_probe, is_file=lambda path: path.name == "soffice"),
        )
    ] == ["libreoffice"]
    monkeypatch.setattr(word_macos, "_unsafe", Event())
    word_macos._unsafe.set()
    assert [c.name for c in find_converters(".docx", probe=mac_probe)] == [
        "pages",
        "libreoffice",
    ]


def test_linux_does_not_probe_for_native_office(
    mac_probe: Probe, tmp_path: Path
) -> None:
    probe = replace(
        mac_probe, os=HostOs.LINUX, which=lambda _name: str(tmp_path / "soffice")
    )
    assert [c.name for c in find_converters(".docx", probe=probe)] == ["libreoffice"]
    assert find_converters(".docm", probe=probe) == []
    assert find_converters(".dot", probe=probe) == []
