import os
import stat
from pathlib import Path

import pymupdf
import pytest
from platform_marks import posix_only

from pdf_signer.core.fsutil import atomic_write_bytes
from pdf_signer.core.save import save_pdf


def fail_directory_close(monkeypatch: pytest.MonkeyPatch, parent: Path) -> list[int]:
    original = os.close
    directory = parent.stat()
    closed = []

    def close(fd: int) -> None:
        info = os.fstat(fd)
        original(fd)
        if os.path.samestat(info, directory):
            closed.append(fd)
            raise OSError("directory close")

    monkeypatch.setattr(os, "close", close)
    return closed


@posix_only("Directory descriptors are used on POSIX")
@pytest.mark.parametrize("operation", ["close", "sync"])
def test_directory_error_after_commit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    operation: str,
) -> None:
    target = tmp_path / "target"
    target.write_bytes(b"old")
    if operation == "close":
        fail_directory_close(monkeypatch, target.parent)
        warning = "Could not close the directory after atomic replacement"
    else:
        fsync = os.fsync

        def sync(fd: int) -> None:
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError("directory sync")
            fsync(fd)

        monkeypatch.setattr(os, "fsync", sync)
        warning = "Could not synchronize the directory after atomic replacement"
    atomic_write_bytes(target, b"new")
    assert target.read_bytes() == b"new"
    assert list(tmp_path.iterdir()) == [target]
    assert warning in caplog.messages


@posix_only("Directory descriptors are used on POSIX")
@pytest.mark.parametrize("close_fails", [False, True])
def test_failed_replace_preserves_original_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, close_fails: bool
) -> None:
    target = tmp_path / "target"
    target.write_bytes(b"old")
    error = OSError("replace")
    original_close = os.close
    closed = []

    def replace(_source: Path, _target: Path) -> None:
        raise error

    def close(fd: int) -> None:
        original_close(fd)
        closed.append(fd)
        if close_fails:
            raise OSError("close")

    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(os, "close", close)
    with pytest.raises(OSError, match="replace") as caught:
        atomic_write_bytes(target, b"new")
    assert caught.value is error
    assert len(closed) == 1
    assert target.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [target]


def test_temp_unlink_error_after_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    target = tmp_path / "target"
    target.write_bytes(b"old")

    def unlink(_path: Path, *, missing_ok: bool = False) -> None:
        assert missing_ok
        raise PermissionError

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", unlink)
        atomic_write_bytes(target, b"new")
    assert target.read_bytes() == b"new"
    assert list(tmp_path.iterdir()) == [target]
    assert (
        "Could not clean up the staging file after atomic replacement"
        in caplog.messages
    )


@posix_only("Directory descriptors are used on POSIX")
def test_save_pdf_succeeds_after_directory_close_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pymupdf.open() as pdf:
        pdf.new_page()
        data = pdf.tobytes()
    target = tmp_path / "saved.pdf"
    closed = fail_directory_close(monkeypatch, target.parent)
    save_pdf(data, target, source=None, expected_pages=1, overwrite=False)
    assert target.read_bytes() == data
    assert len(closed) == 1
