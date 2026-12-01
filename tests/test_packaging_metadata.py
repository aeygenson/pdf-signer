import plistlib
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from ci_installed import check_macos_document_types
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
    check_macos_document_types(path)
    info["CFBundleDocumentTypes"].pop()
    path.write_bytes(plistlib.dumps(info))
    with pytest.raises(ValueError, match="Unexpected installed macOS document types"):
        check_macos_document_types(path)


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


@pytest.mark.parametrize("target", ["windows", "macos"])
def test_signing_cli_skips_without_credentials(target: str, tmp_path: Path) -> None:
    result = subprocess.run(  # noqa: S603  # PY-SEC-2: Fixed script and separate arguments.
        [sys.executable, str(PACKAGING / "signing.py"), target, str(tmp_path)],
        env={},
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "signing skipped: no certificate configured"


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


def _assert_no_secret_bindings(workflows: Path) -> None:
    for path in workflows.rglob("*"):
        if path.is_file():
            workflow = path.read_text(encoding="utf-8")
            # Allow the existing literal signing label. Scan the rest without
            # parsing YAML so folded conditions and inline mappings are covered.
            workflow = re.sub(
                r"^[ \t]*- name: Sign \(skipped without secrets\)[ \t]*$",
                "",
                workflow,
                flags=re.MULTILINE,
            )
            assert not re.search(r"\bsecrets\b", workflow, re.IGNORECASE), path


def test_workflows_have_no_secret_bindings() -> None:
    _assert_no_secret_bindings(ROOT / ".github/workflows")


@pytest.mark.parametrize(
    "content",
    [
        "env:\n  TOKEN: ${{ secrets.DUMMY }}\n",
        "jobs:\n  sample:\n    env:\n      TOKEN: ${{ secrets['DUMMY'] }}\n",
        "jobs:\n  sample:\n    if: secrets[\"DUMMY\"] != ''\n",
        "jobs:\n  sample:\n    if: contains(toJSON(secrets), 'DUMMY')\n",
        "jobs:\n  sample:\n    if: >-\n      toJSON(\n        secrets)\n",
        "env:\n  TOKEN: ${{ toJSON(SECRETS) }}\n",
        "jobs:\n  sample:\n    secrets: inherit\n",
    ],
)
def test_workflow_secret_check_rejects_context_use(
    tmp_path: Path, content: str
) -> None:
    workflow = tmp_path / "alternate.yaml"
    workflow.write_text(content, encoding="utf-8")
    with pytest.raises(AssertionError, match=r"alternate\.yaml"):
        _assert_no_secret_bindings(tmp_path)


def test_workflow_keeps_inert_signing_step() -> None:
    workflow = (ROOT / ".github/workflows/package.yml").read_text(encoding="utf-8")
    blocks = re.split(r"(?=^      - name: )", workflow, flags=re.MULTILINE)
    assert len(blocks) > 1
    signing_steps = [
        block
        for block in blocks
        if block.startswith("      - name: Sign (skipped without secrets)\n")
    ]
    (step,) = signing_steps
    assert re.findall(r"^        if: (.+)$", step, re.MULTILINE) == [
        "github.event_name == 'push' && github.ref == 'refs/heads/main'"
    ]
    assert not re.search(r"^        env:", step, re.MULTILINE)
    assert "        run: python packaging/signing.py " in step


def test_install_docs_direct_users_to_reviewed_main_artifacts() -> None:
    instructions = (ROOT / "docs/install.md").read_text(encoding="utf-8")
    introduction = instructions.split("## Windows x64", maxsplit=1)[0]
    assert "**main** branch" in introduction
    assert "maintainer reviewed" in introduction
    assert "canonical" in introduction
    assert "Do not install artifacts from pull-request runs" in introduction
    without_warning = instructions.replace(
        "Do not install artifacts from pull-request runs", ""
    )
    assert not re.search(r"(?:pull.request|\bPR\b) runs?", without_warning, re.I)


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
