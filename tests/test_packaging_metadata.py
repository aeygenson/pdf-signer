import plistlib
import re
import tomllib
from pathlib import Path

import pytest
from packaging_modules import PACKAGING, ROOT, load

from pdf_signer.core.convert_types import CONVERTIBLE_SUFFIXES


def test_document_types_match_app_and_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    types = load("doctypes.py", monkeypatch)
    assert {row[0] for row in types.DOCUMENT_TYPES} == CONVERTIBLE_SUFFIXES | {".pdf"}
    linux = (PACKAGING / "pdf-signer.desktop.in").read_text(encoding="utf-8")
    mimes = next(
        line.split("=")[1]
        for line in linux.splitlines()
        if line.startswith("MimeType=")
    )
    assert set(mimes.split(";")) - {"", "text/rtf"} == {
        row[1] for row in types.DOCUMENT_TYPES
    }
    assert {suffix: role for suffix, _, _, role in types.DOCUMENT_TYPES} == {
        **dict.fromkeys(CONVERTIBLE_SUFFIXES, "Viewer"),
        ".pdf": "Editor",
    }


def test_windows_associations_only_add_open_with(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    types = load("doctypes.py", monkeypatch)
    entries = types.inno_registry_lines()
    found = set()
    for entry in entries:
        match = re.fullmatch(
            r'Root: HKCU; Subkey: "Software\\Classes\\([^"]+)"; (.+)', entry
        )
        assert match is not None
        key, values = match.groups()
        assert all(
            word not in entry
            for word in ("UserChoice", "RegisteredApplications", "HKLM")
        )
        if key.startswith("."):
            suffix, subkey = key.split("\\", 1)
            assert subkey == "OpenWithProgids"
            assert (
                values
                == 'ValueType: string; ValueName: "PDFSigner.Document"; ValueData: ""; Flags: uninsdeletevalue'
            )
            found.add(suffix)
        else:
            assert key.split("\\")[0] == "PDFSigner.Document" or key.startswith(
                r"Applications\pdf-signer.exe"
            )
            assert values.endswith("Flags: uninsdeletekey")
            if key.endswith(r"\shell\open\command"):
                assert r'""{app}\pdf-signer.exe"" ""%1""' in values
    assert found == CONVERTIBLE_SUFFIXES | {".pdf"}


def test_installer_is_per_user_and_bilingual() -> None:
    script = (PACKAGING / "windows/pdf-signer.iss").read_text(encoding="utf-8")
    assert "PrivilegesRequired=lowest\nPrivilegesRequiredOverridesAllowed=\n" in script
    assert "admin" not in script.lower()
    assert script.count("\nAppId=") == 1
    assert "ArchitecturesAllowed=x64compatible" in script
    assert "ArchitecturesInstallIn64BitMode=x64compatible" in script
    assert '#include "associations.iss"' in script
    assert "compiler:Languages\\Russian.isl" in script
    assert 'Name: "en"; MessagesFile:' in script
    assert 'Name: "ru"; MessagesFile:' in script
    english = re.findall(r"^en\.(\w+)=", script, re.MULTILINE)
    russian = re.findall(r"^ru\.(\w+)=", script, re.MULTILINE)
    assert sorted(english) == sorted(russian) == ["DesktopIcon", "LaunchApp"]


def test_macos_plist_lists_alternate_handlers(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    mac = load("macos/build_macos.py", monkeypatch)
    types = load("doctypes.py", monkeypatch)
    path = tmp_path / "Info.plist"
    path.write_bytes(plistlib.dumps({"CFBundleIdentifier": types.BUNDLE_ID}))
    mac.patch_info_plist(path)
    first = path.read_bytes()
    mac.patch_info_plist(path)
    assert path.read_bytes() == first
    info = plistlib.loads(first)
    assert info["CFBundleIdentifier"] == types.BUNDLE_ID
    assert (
        info["CFBundleShortVersionString"]
        == info["CFBundleVersion"]
        == types.app_version()
    )
    assert info["CFBundleExecutable"] == types.EXE_NAME
    assert info["LSMinimumSystemVersion"] == "14.4"
    assert len(info["CFBundleDocumentTypes"]) == 5
    for entry in info["CFBundleDocumentTypes"]:
        assert entry["LSHandlerRank"] == "Alternate"
        assert entry["CFBundleTypeRole"] in {"Editor", "Viewer"}
    assert b">Owner<" not in first
    assert b">Default<" not in first


def test_signing_needs_complete_credentials(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    signing = load("signing.py", monkeypatch)
    for target, names in signing.REQUIRED.items():
        complete = dict.fromkeys(names, "fake")
        assert not signing.signing_requested({}, target)
        assert not signing.signing_requested({names[0]: "fake"}, target)
        assert not signing.signing_requested({**complete, names[0]: " "}, target)
        assert signing.signing_requested(complete, target)
        with pytest.raises(RuntimeError, match="signing is not implemented"):
            signing.sign(target, tmp_path / "artifact")


def test_workflow_uses_existing_pinned_actions_and_triggers() -> None:
    workflows = ROOT / ".github/workflows"
    package = (workflows / "package.yml").read_text(encoding="utf-8")
    ci = (workflows / "ci.yml").read_text(encoding="utf-8")
    uses = re.findall(r"^\s*uses: (\S+)", package, re.MULTILINE)
    assert uses
    assert all(re.fullmatch(r"actions/[\w-]+@[a-f0-9]{40}", use) for use in uses)
    assert set(uses) == set(re.findall(r"^\s*uses: (\S+)", ci, re.MULTILINE))
    assert (
        package.split("on:\n")[1].split("concurrency:")[0]
        == ci.split("on:\n")[1].split("concurrency:")[0]
    )
    assert "permissions:\n  contents: read" in package
    assert "name: windows-installer" in package
    assert "name: macos-dmg" in package
    assert "name: screenshots-built-" in package
    assert "if: always()" in package
    assert "retention-days: 14" in package
    assert not re.search(r"\b(?:release|tag|gh)\s", package)


def test_workflow_only_uses_secrets_to_gate_signing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    signing = load("signing.py", monkeypatch)
    workflow = (ROOT / ".github/workflows/package.yml").read_text(encoding="utf-8")
    job_env, steps = workflow.split("    steps:\n")
    secret_names = {name for names in signing.REQUIRED.values() for name in names}
    assert set(re.findall(r"secrets\.(\w+)", job_env)) == secret_names
    assert "secrets." not in steps
    assert steps.count("name: Sign (skipped without secrets)") == 2
    for target, names in signing.REQUIRED.items():
        assert re.search(
            rf"name: Sign \(skipped without secrets\)\n +if: [^\n]+env\.{names[0]} != ''\n"
            rf" +run: python packaging/signing.py {target} ",
            steps,
        )


def test_freezer_dependencies_are_build_only() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]
    assert project["optional-dependencies"]["build"] == [
        "pyinstaller==6.22.3",
        "pyinstaller-hooks-contrib==2026.10",
    ]
    assert all(
        "pyinstaller" not in requirement.lower()
        for requirement in project["dependencies"]
    )
