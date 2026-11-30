from dataclasses import replace
from pathlib import Path

import pytest

from pdf_signer.core import converter_find
from pdf_signer.core.converter_find import find_libreoffice
from pdf_signer.core.platform import HostOs, Probe, system_probe


@pytest.mark.parametrize(
    ("host", "key"),
    [
        (HostOs.WINDOWS, "convert.missing.windows"),
        (HostOs.MACOS, "convert.missing.macos"),
    ],
)
def test_desktop_converter_discovery_requires_an_installed_file(
    tmp_path: Path, host: HostOs, key: str
) -> None:
    windows = tmp_path / "Program Files" / "LibreOffice" / "program" / "soffice.exe"
    macos = (
        tmp_path / "Applications" / "LibreOffice.app" / "Contents" / "MacOS" / "soffice"
    )
    probe = Probe(
        host,
        {"ProgramFiles": str(tmp_path / "Program Files")},
        tmp_path,
        pytest.fail,
        lambda path: path.is_relative_to(tmp_path) and path.is_file(),
        Path.is_dir,
        lambda *_args: None,
    )
    assert converter_find.missing_converter_key(probe) == key
    assert converter_find.find_converters(".docx", probe=probe) == []
    installed = windows if host == HostOs.WINDOWS else macos
    installed.parent.mkdir(parents=True)
    installed.touch()
    launcher = converter_find.find_libreoffice(probe=probe)
    assert launcher == converter_find.Converter(str(installed))
    assert [
        item.name for item in converter_find.find_converters(".docx", probe=probe)
    ] == ["libreoffice"]
    assert converter_find.find_converter(".pdf", probe=probe) is None


@pytest.mark.parametrize(
    ("programs", "snap_found", "expected"),
    [
        (
            {"soffice": "/test/soffice", "libreoffice": "/test/libreoffice"},
            False,
            "soffice",
        ),
        ({"libreoffice": "/test/libreoffice"}, False, "libreoffice"),
        ({}, True, "libreoffice"),
        ({"flatpak": "/test/flatpak"}, False, None),
    ],
)
def test_converter_lookup_precedence(
    programs: dict[str, str], *, snap_found: bool, expected: str | None, tmp_path: Path
) -> None:
    probe = replace(
        system_probe(),
        os=HostOs.LINUX,
        which=programs.get,
        home=tmp_path,
        is_file=lambda _path: snap_found,
    )
    found = find_libreoffice(probe=probe)
    if expected is None:
        assert found is None
    else:
        assert found is not None
        assert Path(found.program).name == expected
        assert found.kind == ("snap" if snap_found else "native")


def test_converter_flatpak_grants_workspace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = "org.libreoffice.LibreOffice"
    monkeypatch.setattr(
        converter_find,
        "linux_office_locations",
        lambda home: (home / "snap", (home / "system", home / "user")),
    )
    (tmp_path / "user" / "app" / app).mkdir(parents=True)
    which = {"flatpak": "/test/flatpak"}.get
    probe = replace(system_probe(), os=HostOs.LINUX, which=which, home=tmp_path)
    found = find_libreoffice(probe=probe)
    assert found is not None
    assert found.kind == "flatpak"
    assert found.argv(["--headless"], tmp_path) == [
        "/test/flatpak",
        "run",
        "--command=soffice",
        "--unshare=network",
        f"--filesystem={tmp_path}",
        app,
        "--headless",
    ]
