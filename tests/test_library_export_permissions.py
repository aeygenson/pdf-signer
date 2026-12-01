"""Exercise export permission enforcement before the staged write."""

import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from pdf_signer.core import fsutil, windows_export
from pdf_signer.library.model import LibraryError
from pdf_signer.library.store import Library
from pdf_signer.paths import legacy_backup_dir, library_db


def test_export_stage_failure_preserves_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    library = Library(tmp_path / "library")
    target = tmp_path / "export.json"
    target.write_bytes(b"previous export")
    examined = []

    def deny(_stream: object, _data: bytes, path: Path, _verify: object) -> None:
        assert path.stat().st_size == 0
        examined.append(path)
        raise PermissionError

    monkeypatch.setattr(fsutil, "_write_staged", deny)
    with pytest.raises(LibraryError, match="save_failed"):
        library.export_to(target)
    assert target.read_bytes() == b"previous export"
    assert len(examined) == 1
    assert not examined[0].exists()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows DACL integration")
def test_windows_export_creates_stage_with_private_permissions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    icacls = shutil.which("icacls")
    assert icacls is not None
    shared = tmp_path / "shared"
    shared.mkdir()
    subprocess.run(  # noqa: S603  # PY-SEC-2: Resolved OS tool and separate arguments.
        [icacls, str(shared), "/grant", "*S-1-1-0:(OI)(CI)(IO)F"],
        capture_output=True,
        check=True,
        timeout=10,
    )
    target = shared / "export.json"
    library = Library(tmp_path / "library")

    def reject_inheriting_stage() -> None:
        pytest.fail("Windows export used an ordinary temporary file")

    monkeypatch.setattr(
        fsutil, "NamedTemporaryFile", lambda **_kwargs: reject_inheriting_stage()
    )
    library.export_to(target)
    acl = subprocess.run(  # noqa: S603  # PY-SEC-2: Resolved OS tool and separate arguments.
        [icacls, str(target)], capture_output=True, check=True, timeout=10
    ).stdout
    assert b"(I)" not in acl
    assert b":(F)" in acl


@pytest.mark.skipif(sys.platform != "win32", reason="Windows volume and DACL policy")
def test_windows_private_creation_failure_preserves_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    library = Library(tmp_path / "library")
    target = tmp_path / "export.json"
    target.write_bytes(b"previous export")
    failed = []

    def deny_create(stage: Path, sid: str | None) -> int:
        assert sid is not None
        assert not stage.exists()
        failed.append(stage)
        raise PermissionError

    monkeypatch.setattr(windows_export, "_create_handle", deny_create)
    with pytest.raises(LibraryError, match="save_failed"):
        library.export_to(target)
    assert target.read_bytes() == b"previous export"
    assert len(failed) == 1
    assert not failed[0].exists()


@pytest.mark.parametrize("protected_path", [library_db, legacy_backup_dir])
def test_export_refuses_case_alias(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    protected_path: Callable[[Path], Path],
) -> None:
    library = Library(tmp_path)
    original = protected_path(tmp_path)
    alias = original.with_name(original.name.upper())
    preserved = original
    target = alias
    if protected_path is legacy_backup_dir:
        original.mkdir()
        preserved = original / "preserved.json"
        preserved.write_bytes(b"legacy library")
        target = alias / "export.json"
    saved = preserved.read_bytes()
    if not alias.exists():
        # Model case-insensitive stat results when the volume is case-sensitive.
        original_stat = Path.stat

        def stat(path: Path, *, follow_symlinks: bool = True) -> os.stat_result:
            if path == alias:
                path = original
            return original_stat(path, follow_symlinks=follow_symlinks)

        monkeypatch.setattr(Path, "stat", stat)

    with pytest.raises(LibraryError, match="save_failed"):
        library.export_to(target)
    assert preserved.read_bytes() == saved
