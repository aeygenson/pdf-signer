import configparser
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from time import perf_counter
from typing import Final

import pytest
from platform_marks import posix_only

ROOT: Final = Path(__file__).resolve().parents[1]


@posix_only("The source installer requires POSIX")
@pytest.mark.skipif(sys.platform != "linux", reason="Linux desktop installer")
def test_install_sh_registers_clean_profile(tmp_path: Path) -> None:
    required = os.environ.get("PDF_SIGNER_REQUIRE_INSTALL_SH") == "1"
    if not required:
        pytest.skip("Set PDF_SIGNER_REQUIRE_INSTALL_SH=1 to run the real pip install")
    assert shutil.which("python3.14"), "Python 3.14 is required for the installer"
    bash = shutil.which("bash")
    assert bash is not None
    home = tmp_path / "home"
    data = tmp_path / "data"
    env = {**os.environ, "HOME": str(home), "XDG_DATA_HOME": str(data)}
    started = perf_counter()
    result = subprocess.run(  # noqa: S603  # PY-SEC-2: Run the checked-in installer under a temporary profile.
        [bash, str(ROOT / "install.sh")],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=600,
    )
    elapsed = perf_counter() - started
    assert result.returncode == 0, result.stdout + result.stderr
    assert elapsed <= 300, f"install.sh took {elapsed:.2f} s, exceeding 300 s"
    desktop = data / "applications" / "pdf-signer.desktop"
    parser = configparser.ConfigParser(interpolation=None)
    assert parser.read(desktop, encoding="utf-8") == [str(desktop)]
    entry = parser["Desktop Entry"]
    assert entry["Name"] == "PDF Signer"
    launcher, file_arg = shlex.split(entry["Exec"])
    assert Path(launcher) == home / ".local" / "bin" / "pdf-signer"
    assert Path(launcher).is_file()
    assert os.access(launcher, os.X_OK)
    assert file_arg == "%f"
    assert {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.oasis.opendocument.text",
    } <= set(entry["MimeType"].split(";"))
    assert (data / "icons/hicolor/scalable/apps" / f"{entry['Icon']}.svg").is_file()
    if validator := shutil.which("desktop-file-validate"):
        subprocess.run(  # noqa: S603  # PY-SEC-2: Validate the desktop file generated in the temporary profile.
            [validator, str(desktop)], check=True, timeout=10
        )
