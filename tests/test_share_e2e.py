import json
import os
import signal
import stat
import sys
import time
from pathlib import Path

import pytest

from pdf_signer.core.share import ShareService, TargetId
from pdf_signer.core.share.linux import LinuxBackend
from pdf_signer.core.share.linux_env import system_env

pytestmark = pytest.mark.skipif(
    sys.platform != "linux", reason="Exercises the Linux xdg-email desktop backend"
)

_RECORDER = """#!/bin/sh
PYEXE -c 'import json,sys; open(sys.argv[1],"a").write(json.dumps(sys.argv[2:])+"\\n")' "$REC" "$0" "$@"
"""


def _fake(directory: Path, name: str, body: str) -> None:
    program = directory / name
    program.write_text(body, encoding="utf-8")
    program.chmod(program.stat().st_mode | stat.S_IXUSR)


@pytest.fixture
def fake_desktop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    data = tmp_path / "data"
    (data / "applications").mkdir(parents=True)
    (data / "applications" / "kmail.desktop").write_text(
        "[Desktop Entry]\nExec=kmail %u\nCategories=Email;\n", encoding="utf-8"
    )
    _fake(bin_dir, "xdg-mime", "#!/bin/sh\necho kmail.desktop\n")
    _fake(bin_dir, "kmail", "#!/bin/sh\nexit 0\n")
    _fake(bin_dir, "xdg-email", _RECORDER.replace("PYEXE", sys.executable))
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.setenv("XDG_DATA_HOME", str(data))
    monkeypatch.setenv("XDG_DATA_DIRS", str(data))
    monkeypatch.setenv("REC", str(tmp_path / "rec.log"))
    monkeypatch.setenv("HOME", str(tmp_path))
    return bin_dir


@pytest.mark.usefixtures("fake_desktop")
def test_real_processes_receive_exact_argv(
    tmp_path: Path,
) -> None:
    service = ShareService(LinuxBackend(system_env()))
    assert TargetId.MAIL in {t.id for t in service.targets(refresh=True)}
    name = "Резюме 'q' \"d\" a b.pdf"
    path = tmp_path / name
    path.write_bytes(b"%PDF")
    assert service.share(TargetId.MAIL, path).ok
    time.sleep(0.5)
    lines = (tmp_path / "rec.log").read_text(encoding="utf-8").splitlines()
    argv = json.loads(lines[-1])
    assert argv[1:] == ["--utf8", "--subject", name, "--attach", str(path)]


def test_mail_helper_cannot_use_conflicting_environment(
    fake_desktop: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MAILER", "thunderbird")
    monkeypatch.setenv("KDE_SESSION_VERSION", "6")
    _fake(
        fake_desktop,
        "xdg-email",
        '#!/bin/sh\n[ "$MAILER" = "$EXPECTED_MAILER" ]\n',
    )
    monkeypatch.setenv("EXPECTED_MAILER", str(fake_desktop / "kmail"))
    path = tmp_path / "signed.pdf"
    path.touch()
    assert ShareService().share(TargetId.MAIL, path).ok


def test_xdg_email_declines_unsafe_mailer_path(
    fake_desktop: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unsafe_bin = fake_desktop.rename(tmp_path / "mail;programs")
    monkeypatch.setenv("PATH", str(unsafe_bin))
    path = tmp_path / "signed.pdf"
    path.touch()
    service = ShareService()
    assert TargetId.MAIL not in {target.id for target in service.targets(refresh=True)}
    assert not service.share(TargetId.MAIL, path).ok
    assert not (tmp_path / "rec.log").exists()


def test_failing_launcher_reports_error_and_hanging_one_does_not_block(
    fake_desktop: Path,
    tmp_path: Path,
) -> None:
    path = tmp_path / "a.pdf"
    path.write_bytes(b"%PDF")
    service = ShareService(LinuxBackend(system_env()))
    service.targets(refresh=True)
    _fake(fake_desktop, "xdg-email", "#!/bin/sh\nexit 3\n")
    result = service.share(TargetId.MAIL, path)
    assert not result.ok
    assert result.error_key == "share.error.failed"
    _fake(
        fake_desktop,
        "xdg-email",
        f"#!/bin/sh\necho $$ > {tmp_path}/hang.pid\nexec /bin/sleep 30\n",
    )
    start = time.monotonic()
    result = service.share(TargetId.MAIL, path)
    assert result.ok
    assert time.monotonic() - start < 5
    time.sleep(0.2)
    os.kill(int((tmp_path / "hang.pid").read_text()), signal.SIGTERM)
