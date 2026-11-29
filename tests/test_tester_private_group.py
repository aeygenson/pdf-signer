import os
import sys
from pathlib import Path
from typing import NoReturn

import pytest
from platform_marks import posix_only

from pdf_signer.core.fsutil import ensure_safe_parent

pytestmark = posix_only("POSIX group permission and symbolic link checks")


def _fake(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    pw_gid: int,
    gname: str,
    members: tuple[str, ...] = (),
) -> None:
    if sys.platform == "win32":
        pytest.skip("Requires POSIX account and group APIs")
    import grp  # noqa: PLC0415  # PY-IMP-5: Import POSIX-only modules after pytest applies the platform guard.
    import pwd  # noqa: PLC0415  # PY-IMP-5: Import POSIX-only modules after pytest applies the platform guard.

    gid = tmp_path.stat().st_gid
    uid = os.geteuid()
    acc = pwd.struct_passwd(("signer", "", uid, pw_gid, "", "/", ""))
    grp_ = grp.struct_group((gname, "", gid, list(members)))
    monkeypatch.setattr(pwd, "getpwuid", lambda _: acc)
    monkeypatch.setattr(pwd, "getpwall", lambda: [acc])
    monkeypatch.setattr(grp, "getgrgid", lambda _: grp_)


def _tree(tmp_path: Path, mode: int) -> Path:
    a = tmp_path / "a"
    a.mkdir()
    a.chmod(mode)
    return a / "lib" / "x.json"


def test_private_ok(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _fake(monkeypatch, tmp_path, pw_gid=tmp_path.stat().st_gid, gname="signer")
    ensure_safe_parent(_tree(tmp_path, 0o775), create=True)


def test_supplementary_group_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _fake(monkeypatch, tmp_path, pw_gid=tmp_path.stat().st_gid + 1, gname="signer")
    with pytest.raises(PermissionError):
        ensure_safe_parent(_tree(tmp_path, 0o775), create=True)


def test_group_name_mismatch_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _fake(monkeypatch, tmp_path, pw_gid=tmp_path.stat().st_gid, gname="staff")
    with pytest.raises(PermissionError):
        ensure_safe_parent(_tree(tmp_path, 0o775), create=True)


@pytest.mark.parametrize("mode", [0o777, 0o757, 0o772])
def test_other_writable_rejected_even_private(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mode: int
) -> None:
    _fake(monkeypatch, tmp_path, pw_gid=tmp_path.stat().st_gid, gname="signer")
    with pytest.raises(PermissionError):
        ensure_safe_parent(_tree(tmp_path, mode), create=True)


def test_symlink_ancestor_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _fake(monkeypatch, tmp_path, pw_gid=tmp_path.stat().st_gid, gname="signer")
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "link").symlink_to(real)
    with pytest.raises(PermissionError):
        ensure_safe_parent(tmp_path / "link" / "lib" / "x.json", create=True)


def test_user_missing_from_passwd_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import pwd  # noqa: PLC0415  # PY-IMP-5: Import POSIX-only modules after pytest applies the platform guard.

    _fake(monkeypatch, tmp_path, pw_gid=tmp_path.stat().st_gid, gname="signer")

    def boom(_: object) -> NoReturn:
        raise KeyError

    monkeypatch.setattr(pwd, "getpwuid", boom)
    with pytest.raises(PermissionError):
        ensure_safe_parent(_tree(tmp_path, 0o775), create=True)
