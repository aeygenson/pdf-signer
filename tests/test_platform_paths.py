from dataclasses import replace
from pathlib import Path

import pytest

from pdf_signer import paths
from pdf_signer.core.platform import (
    HostOs,
    current_os,
    macos_office_locations,
    system_probe,
    windows_office_locations,
)
from pdf_signer.library.store import Library
from pdf_signer.settings import Settings


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("linux", HostOs.LINUX),
        ("linux2", HostOs.LINUX),
        ("win32", HostOs.WINDOWS),
        ("darwin", HostOs.MACOS),
        ("freebsd", HostOs.OTHER),
    ],
)
def test_platform_mapping(name: str, expected: HostOs) -> None:
    assert current_os(name) == expected


@pytest.mark.parametrize("appdata", ["absolute", "relative", "unset"])
def test_windows_paths(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, appdata: str
) -> None:
    monkeypatch.setattr(paths, "current_os", lambda: HostOs.WINDOWS)
    base = Path.home() / "AppData" / "Roaming"
    if appdata == "unset":
        monkeypatch.delenv("APPDATA")
    elif appdata == "relative":
        monkeypatch.setenv("APPDATA", "relative")
    else:
        base = tmp_path / "custom profile"
        monkeypatch.setenv("APPDATA", str(base))
    expected = base / "pdf-signer"
    assert paths.config_dir() == paths.data_dir() == paths.library_dir() == expected


def test_macos_paths_ignore_xdg(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(paths, "current_os", lambda: HostOs.MACOS)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    expected = Path.home() / "Library" / "Application Support" / "pdf-signer"
    assert paths.config_dir() == paths.data_dir() == paths.library_dir() == expected


def test_linux_paths_resolve_at_call_time(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(paths, "current_os", lambda: HostOs.LINUX)
    assert paths.config_dir() == Path.home() / ".config" / "pdf-signer"
    assert paths.data_dir() == Path.home() / ".local" / "share" / "pdf-signer"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    assert paths.config_dir() == tmp_path / "config" / "pdf-signer"
    assert paths.data_dir() == tmp_path / "data" / "pdf-signer"


def test_storage_roundtrip_uses_host_paths(tmp_path: Path) -> None:
    if current_os() == HostOs.WINDOWS:
        config = data = tmp_path / "roaming"
    elif current_os() == HostOs.MACOS:
        config = data = tmp_path / "home" / "Library" / "Application Support"
    else:
        config = tmp_path / "home" / ".config"
        data = tmp_path / "home" / ".local" / "share"
    Settings(theme="dark").save()
    Library().add_person("Existing")
    assert (config / "pdf-signer" / "settings.json").is_file()
    assert (data / "pdf-signer" / "library.sqlite3").is_file()
    assert Settings.load().theme == "dark"
    assert Library().people()[-1].name == "Existing"


def test_linux_config_with_absolute_xdg_needs_no_home(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(paths, "current_os", lambda: HostOs.LINUX)
    monkeypatch.setattr(Path, "home", pytest.fail)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert paths.config_dir() == tmp_path / "pdf-signer"


def test_windows_office_candidates(tmp_path: Path) -> None:
    def registry(hive: str, key: str, name: str) -> str:
        assert (hive, key, name) == (
            "HKLM",
            r"SOFTWARE\LibreOffice\UNO\InstallPath",
            "",
        )
        return str(tmp_path / "registry program")

    probe = replace(
        system_probe(),
        os=HostOs.WINDOWS,
        registry=registry,
        env={
            "ProgramFiles": str(tmp_path / "64 bit"),
            "ProgramFiles(x86)": str(tmp_path / "32 bit"),
        },
    )
    assert windows_office_locations(probe) == (
        tmp_path / "registry program" / "soffice.exe",
        tmp_path / "64 bit" / "LibreOffice" / "program" / "soffice.exe",
        tmp_path / "32 bit" / "LibreOffice" / "program" / "soffice.exe",
    )
    assert (
        windows_office_locations(replace(probe, env={}, registry=lambda *_: None)) == ()
    )
    relative_probe = replace(
        probe, env={"ProgramFiles": "relative"}, registry=lambda *_: "relative"
    )
    assert windows_office_locations(relative_probe) == ()


def test_macos_office_candidates(tmp_path: Path) -> None:
    probe = replace(system_probe(), os=HostOs.MACOS, home=tmp_path)
    system, personal = macos_office_locations(probe)
    relative = Path("Applications/LibreOffice.app/Contents/MacOS/soffice")
    assert system == Path("/Applications").parent / relative
    assert personal == tmp_path / relative
