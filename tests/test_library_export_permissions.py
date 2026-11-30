"""Exercise export permission enforcement before the staged write."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from pdf_signer.core import fsutil
from pdf_signer.library.model import LibraryError
from pdf_signer.library.store import Library


def test_export_permission_failure_preserves_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    library = Library(tmp_path / "library")
    target = tmp_path / "export.json"
    target.write_bytes(b"previous export")
    examined = []

    def deny(path: Path) -> None:
        assert path.read_bytes() == b""
        examined.append(path)
        raise PermissionError

    monkeypatch.setattr(fsutil, "prepare_export_permissions", deny)
    with pytest.raises(LibraryError, match="save_failed"):
        library.export_to(target)
    assert target.read_bytes() == b"previous export"
    assert len(examined) == 1
    assert not examined[0].exists()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows DACL integration")
def test_windows_export_removes_inherited_read_access(tmp_path: Path) -> None:
    icacls = shutil.which("icacls")
    assert icacls is not None
    shared = tmp_path / "shared"
    shared.mkdir()
    subprocess.run(  # noqa: S603  # PY-SEC-2: Resolved OS tool and separate arguments.
        [icacls, str(shared), "/grant", "*S-1-1-0:(OI)(CI)R"],
        capture_output=True,
        check=True,
        timeout=10,
    )
    target = shared / "export.json"
    Library(tmp_path / "library").export_to(target)
    acl = subprocess.run(  # noqa: S603  # PY-SEC-2: Resolved OS tool and separate arguments.
        [icacls, str(target)], capture_output=True, check=True, timeout=10
    ).stdout
    assert b"(I)" not in acl
    assert b":(F)" in acl


@pytest.mark.skipif(sys.platform != "win32", reason="Windows volume and icacls policy")
def test_windows_icacls_failure_refuses_acl_volume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    library = Library(tmp_path / "library")
    target = tmp_path / "export.json"
    target.write_bytes(b"previous export")
    run = subprocess.run
    failed = []

    def fail_icacls(
        args: list[str | Path], *, capture_output: bool, check: bool, timeout: int
    ) -> subprocess.CompletedProcess[bytes]:
        if Path(args[0]).name == "icacls.exe":
            stage = Path(args[1])
            assert stage.read_bytes() == b""
            failed.append(stage)
            raise subprocess.CalledProcessError(1, args)
        return run(args, capture_output=capture_output, check=check, timeout=timeout)

    monkeypatch.setattr(subprocess, "run", fail_icacls)
    with pytest.raises(LibraryError, match="save_failed"):
        library.export_to(target)
    assert target.read_bytes() == b"previous export"
    assert len(failed) == 1
    assert not failed[0].exists()
