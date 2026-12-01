"""Exercise installation and removal on the native packaging runners."""

import os
import plistlib
import shutil
import subprocess
import sys
import time
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Final

if sys.platform == "win32":
    import winreg

CLASSES: Final = r"Software\Classes"
PROG_ID: Final = "PDFSigner.Document"
APPLICATION: Final = r"Applications\pdf-signer.exe"
SUFFIXES: Final = (".pdf", ".docx", ".doc", ".odt", ".rtf")


def run(
    argv: Sequence[str], *, env: Mapping[str, str] | None = None, timeout: int = 120
) -> None:
    subprocess.run(argv, env=env, check=True, timeout=timeout)  # noqa: S603  # PY-SEC-2: Fixed tools and separate arguments.


def _registry(key: str, name: str) -> tuple[object, int] | None:
    if sys.platform == "win32":
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, rf"{CLASSES}\{key}"
            ) as handle:
                value, kind = winreg.QueryValueEx(handle, name)
        except FileNotFoundError:
            return None  # This key or value has no registration.
        return value, kind
    raise OSError("The registry check requires Windows")


def _key_exists(key: str) -> bool:
    if sys.platform == "win32":
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{CLASSES}\{key}"):
                return True
        except FileNotFoundError:
            return False  # The uninstaller removed the application-owned key.
    raise OSError("The registry check requires Windows")


def _check_associations(
    defaults: dict[str, tuple[object, int] | None], *, installed: bool
) -> None:
    for suffix, default in defaults.items():
        if _registry(suffix, "") != default:
            raise ValueError(f"{suffix} default association changed")
        value = _registry(rf"{suffix}\OpenWithProgids", PROG_ID)
        if (value is not None) != installed:
            raise ValueError(f"{suffix} OpenWithProgids entry has unexpected state")
        if value is not None and value[0] != "":
            raise ValueError(f"{suffix} OpenWithProgids entry has unexpected data")
    for key in (PROG_ID, APPLICATION):
        if _key_exists(key) != installed:
            raise ValueError(f"{key} registration has unexpected state")


@contextmanager
def windows_install(installer: Path, profile: Path, log: Path) -> Iterator[Path]:
    defaults = {suffix: _registry(suffix, "") for suffix in SUFFIXES}
    _check_associations(defaults, installed=False)
    env = {**os.environ, "APPDATA": str(profile)}
    folder = profile / "Installed PDF Signer"
    appdata = profile / "pdf-signer"
    appdata.mkdir()
    marker = appdata / "keep.txt"
    marker.write_text("Keep user data", encoding="utf-8")
    run(
        [
            str(installer),
            "/VERYSILENT",
            "/SUPPRESSMSGBOXES",
            "/NORESTART",
            "/CURRENTUSER",
            f"/LOG={log}",
            f"/DIR={folder}",
        ],
        env=env,
    )
    try:
        _check_associations(defaults, installed=True)
        executable = folder / "pdf-signer.exe"
        command_key = rf"{APPLICATION}\shell\open\command"
        if _key_exists(command_key):
            command = _registry(command_key, "")
            if command is None or command[0] != f'"{executable}" "%1"':
                raise ValueError(
                    "Open with command does not point to the installed app"
                )
        yield executable
    finally:
        run(
            [
                str(folder / "unins000.exe"),
                "/VERYSILENT",
                "/SUPPRESSMSGBOXES",
                "/NORESTART",
            ],
            env=env,
        )
        # The uninstaller's self-cleanup process can outlive unins000.exe.
        deadline = time.monotonic() + 20
        while folder.exists() and time.monotonic() < deadline:
            time.sleep(0.2)
        if folder.exists() or not marker.is_file():
            raise ValueError(
                "Uninstall did not remove the app and preserve the user data"
            )
        _check_associations(defaults, installed=False)


def check_macos_document_types(plist: Path) -> None:
    with plist.open("rb") as stream:
        info = plistlib.load(stream)
    types = {
        f".{extension}"
        for entry in info.get("CFBundleDocumentTypes", [])
        if entry.get("LSHandlerRank") == "Alternate" and entry.get("LSItemContentTypes")
        for extension in entry.get("CFBundleTypeExtensions", [])
    }
    if types != set(SUFFIXES):
        raise ValueError(f"Unexpected installed macOS document types: {sorted(types)}")


def macos_copy(dmg: Path, profile: Path) -> Path:
    mount = profile / "mount"
    mount.mkdir()
    run(
        [
            "/usr/bin/hdiutil",
            "attach",
            "-nobrowse",
            "-readonly",
            "-mountpoint",
            str(mount),
            str(dmg),
        ]
    )
    name = "PDF Signer.app"
    app = profile / name
    try:
        shutil.copytree(mount / name, app, symlinks=True)
    finally:
        try:
            run(["/usr/bin/hdiutil", "detach", str(mount)])
        except subprocess.CalledProcessError:
            run(["/usr/bin/hdiutil", "detach", "-force", str(mount)])
    plist = app / "Contents/Info.plist"
    run(["/usr/bin/plutil", "-lint", str(plist)])
    check_macos_document_types(plist)
    run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)])
    return app
