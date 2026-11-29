import os
import sys
from pathlib import Path

import pytest
from platform_marks import posix_only

from pdf_signer.core import fsutil
from pdf_signer.library import scan_source
from pdf_signer.library.scan_source import ScanError


@posix_only("Creating symbolic links can require Windows privileges")
def test_symlinked_ancestor_rejected_even_for_existing_private_dir(
    tmp_path: Path,
) -> None:
    real = tmp_path / "real"
    real.mkdir(mode=0o700)
    (real / "data").mkdir(mode=0o700)
    link = tmp_path / "link"
    link.symlink_to(real)
    with pytest.raises(PermissionError):
        fsutil.ensure_private_dir(link / "data", create=False)


@posix_only("POSIX mode bits")
def test_other_writable_ancestor_rejected_and_nothing_created(tmp_path: Path) -> None:
    shared = tmp_path / "shared"
    shared.mkdir()
    shared.chmod(0o777)
    with pytest.raises(PermissionError):
        fsutil.ensure_private_dir(shared / "a" / "lib", create=True)
    assert list(shared.iterdir()) == []


def test_normal_path_creates_private_dir(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b"
    fsutil.ensure_private_dir(target)
    assert target.is_dir()
    if os.name == "posix":
        assert (target.stat().st_mode & 0o777) == 0o700


@posix_only("POSIX FIFOs")
def test_fifo_scan_input_refused_without_blocking(tmp_path: Path) -> None:
    if sys.platform == "win32":
        pytest.skip("Requires POSIX FIFO creation")
    fifo = tmp_path / "s.png"
    os.mkfifo(fifo)
    with pytest.raises(ScanError):
        scan_source.load_sheet(fifo)


def test_directory_scan_input_refused(tmp_path: Path) -> None:
    d = tmp_path / "d.png"
    d.mkdir()
    with pytest.raises(ScanError):
        scan_source.load_sheet(d)


def test_file_just_over_limit_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(scan_source, "_INPUT_LIMIT", 1000)
    f = tmp_path / "big.png"
    f.write_bytes(b"\x89PNG" + b"0" * 1000)
    with pytest.raises(ScanError):
        scan_source.load_sheet(f)
