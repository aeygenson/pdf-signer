"""Open a PDF in the packaged app, capture its window, and quit."""

import argparse
import json
import os
import subprocess
import time
import zipfile
from collections.abc import Mapping, Sequence
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol, cast

from ci_installed import macos_copy, windows_install
from ci_screenshots import capture_desktop, sample_pdf, validate_png
from export_sample import export_sample


class RunningApp(Protocol):
    def executableURL(self) -> AppURL | None: ...  # noqa: N802  # PY-NAME-2: AppKit selector.
    def terminate(self) -> bool: ...
    def forceTerminate(self) -> bool: ...  # noqa: N802  # PY-NAME-2: AppKit selector.


class AppURL(Protocol):
    def path(self) -> str | None: ...


class AppLookup(Protocol):
    def runningApplicationsWithBundleIdentifier_(  # noqa: N802  # PY-NAME-2: AppKit selector.
        self, identifier: str
    ) -> Sequence[RunningApp]: ...


def _mac_apps(profile: Path) -> list[RunningApp]:
    lookup = cast(AppLookup, import_module("AppKit").NSRunningApplication)
    executable = profile / "PDF Signer.app/Contents/MacOS/pdf-signer"
    apps = []
    for app in lookup.runningApplicationsWithBundleIdentifier_(
        "app.pdfsigner.PDFSigner"
    ):
        url = app.executableURL()
        if (
            url is not None
            and (filename := url.path())
            and Path(filename).resolve() == executable
        ):
            apps.append(app)
    return apps


def _windows_window(pid: int, *, close: bool = False) -> str:
    powershell = (
        Path(os.environ["SYSTEMROOT"])
        / "System32/WindowsPowerShell/v1.0/powershell.exe"
    )
    command = "$p = Get-Process -Id $env:PDF_SIGNER_SMOKE_PID -ErrorAction Stop; " + (
        "if (!$p.CloseMainWindow()) { exit 1 }" if close else "$p.MainWindowTitle"
    )
    result = subprocess.run(  # noqa: S603  # PY-SEC-2: Fixed PowerShell script and environment input.
        [str(powershell), "-NoProfile", "-NonInteractive", "-Command", command],
        env={**os.environ, "PDF_SIGNER_SMOKE_PID": str(pid)},
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    return result.stdout


def _opened(settings: Path, sample: Path) -> bool:
    try:
        contents = json.loads(settings.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return False  # First launch creates the settings file.
    return any(
        Path(value).resolve() == sample for value in contents.get("recent_files", [])
    )


def _wait_for_pdf(
    process: subprocess.Popen[bytes], settings: Path, sample: Path
) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise ValueError(
                f"App exited before opening the PDF ({process.returncode})"
            )
        if _opened(settings, sample):
            return
        time.sleep(0.2)
    raise TimeoutError(
        f"{sample.name} did not appear in recent files within 30 seconds"
    )


def _exercise(
    argv: Sequence[str],
    sample: Path,
    settings: Path,
    platform: str,
    *,
    env: Mapping[str, str],
    screenshot: Path | None = None,
) -> None:
    with TemporaryDirectory() as diagnostics:
        stderr = Path(diagnostics) / "stderr.txt"
        with (
            stderr.open("wb") as stream,
            subprocess.Popen(  # noqa: S603  # PY-SEC-2: Executable and sample are separate arguments.
                argv, env=env, stderr=stream
            ) as process,
        ):
            try:
                _wait_for_pdf(process, settings, sample)
                if platform == "windows" and sample.name not in _windows_window(
                    process.pid
                ):
                    raise ValueError(
                        f"{sample.name} missing from the Windows main window title"
                    )
                if screenshot is not None:
                    time.sleep(
                        1
                    )  # Give the PDF render worker time to paint before capture.
                    capture_desktop(platform, screenshot)
                    validate_png(screenshot, 600)
                if platform == "windows":
                    _windows_window(process.pid, close=True)
                elif not any(app.terminate() for app in _mac_apps(sample.parent)):
                    raise ValueError("macOS did not accept the app termination request")
                if process.wait(timeout=20) != 0:
                    raise ValueError(f"App exit status was {process.returncode}")
            finally:
                if process.poll() is None:
                    if platform == "cocoa":
                        for app in _mac_apps(sample.parent):
                            app.forceTerminate()
                    process.kill()
                    process.wait(timeout=10)
                errors = stderr.read_text(encoding="utf-8", errors="replace")
                if "Traceback" in errors:
                    raise RuntimeError(errors)


def _profile_env(profile: Path) -> dict[str, str]:
    env = os.environ.copy()
    for name in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
        env[name] = str(profile)
    for name in ("QT_QPA_PLATFORM", "XDG_CONFIG_HOME", "XDG_DATA_HOME"):
        env.pop(name, None)
    return env


def _exercise_mapi_helper(executable: Path, env: Mapping[str, str]) -> None:
    result = subprocess.run(  # noqa: S603  # PY-SEC-2: Installed executable and fixed helper arguments.
        [str(executable), "-I", "-m", "pdf_signer.core.share.windows_mapi"],
        env=env,
        check=False,
        timeout=20,
    )
    # The helper exits with usage status before loading MAPI when no path is given.
    if result.returncode != 2:
        raise ValueError(f"MAPI helper exit status was {result.returncode}, expected 2")


def _exercise_export(executable: Path, profile: Path, env: Mapping[str, str]) -> None:
    source = profile / "export.pdf"
    export_sample(source)
    result = subprocess.run(  # noqa: S603  # PY-SEC-2: Executable and fixture are separate arguments.
        [str(executable), str(source)],
        env={**env, "PDF_SIGNER_EXPORT_SMOKE": str(profile)},
        check=False,
        timeout=100,
    )
    if result.returncode:
        raise ValueError(f"Frozen export failed with status {result.returncode}")
    for extension, member in (
        ("docx", "word/document.xml"),
        ("xlsx", "xl/workbook.xml"),
    ):
        with zipfile.ZipFile(profile / f"smoke.{extension}") as package:
            if member not in package.namelist() or package.testzip() is not None:
                raise ValueError(
                    f"Frozen export produced an invalid {extension} package"
                )


def _macos(dmg: Path, profile: Path, out: Path) -> None:
    app = macos_copy(dmg, profile)
    executable = app / "Contents/MacOS/pdf-signer"
    sample = profile / "sample.pdf"
    sample_pdf(sample)
    relative = Path("Library/Application Support/pdf-signer/settings.json")
    env = _profile_env(profile)
    _exercise_export(executable, profile, env)
    _exercise(
        [str(executable), str(sample)],
        sample,
        profile / relative,
        "cocoa",
        env=env,
        screenshot=out / "built-macos-arm-main.png",
    )
    # A fresh document distinguishes the LaunchServices event from the argv run.
    event_sample = profile / "file-open.pdf"
    sample_pdf(event_sample)
    _exercise(
        ["/usr/bin/open", "-n", "-W", "-a", str(app), str(event_sample)],
        event_sample,
        Path.home() / relative,
        "cocoa",
        env=os.environ,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--expect-platform", required=True, choices=("windows", "cocoa")
    )
    args = parser.parse_args()
    artifact = args.app.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="pdf-signer-built-") as directory:
        profile = Path(directory).resolve()
        if args.expect_platform == "windows":
            sample = profile / "sample.pdf"
            sample_pdf(sample)
            with windows_install(
                artifact, profile, out / "inno-install.log"
            ) as executable:
                env = _profile_env(profile)
                _exercise_mapi_helper(executable, env)
                _exercise_export(executable, profile, env)
                _exercise(
                    [str(executable), str(sample)],
                    sample,
                    profile / "pdf-signer/settings.json",
                    "windows",
                    env=env,
                    screenshot=out / "built-windows-main.png",
                )
        else:
            _macos(artifact, profile, out)


if __name__ == "__main__":
    main()
