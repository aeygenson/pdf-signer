import os

import pytest

from pdf_signer.core.fsutil import ensure_safe_parent

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX modes")


def _fake(monkeypatch, tmp_path, *, pw_gid, gname, members=()):
    import grp
    import pwd

    gid = tmp_path.stat().st_gid
    uid = os.geteuid()
    acc = pwd.struct_passwd(("signer", "", uid, pw_gid, "", "/", ""))
    grp_ = grp.struct_group((gname, "", gid, list(members)))
    monkeypatch.setattr(pwd, "getpwuid", lambda _: acc)
    monkeypatch.setattr(pwd, "getpwall", lambda: [acc])
    monkeypatch.setattr(grp, "getgrgid", lambda _: grp_)


def _tree(tmp_path, mode):
    a = tmp_path / "a"
    a.mkdir()
    a.chmod(mode)
    return a / "lib" / "x.json"


def test_private_ok(monkeypatch, tmp_path):
    _fake(monkeypatch, tmp_path, pw_gid=tmp_path.stat().st_gid, gname="signer")
    ensure_safe_parent(_tree(tmp_path, 0o775), create=True)


def test_supplementary_group_rejected(monkeypatch, tmp_path):
    _fake(monkeypatch, tmp_path, pw_gid=tmp_path.stat().st_gid + 1, gname="signer")
    with pytest.raises(PermissionError):
        ensure_safe_parent(_tree(tmp_path, 0o775), create=True)


def test_group_name_mismatch_rejected(monkeypatch, tmp_path):
    _fake(monkeypatch, tmp_path, pw_gid=tmp_path.stat().st_gid, gname="staff")
    with pytest.raises(PermissionError):
        ensure_safe_parent(_tree(tmp_path, 0o775), create=True)


@pytest.mark.parametrize("mode", [0o777, 0o757, 0o772])
def test_other_writable_rejected_even_private(monkeypatch, tmp_path, mode):
    _fake(monkeypatch, tmp_path, pw_gid=tmp_path.stat().st_gid, gname="signer")
    with pytest.raises(PermissionError):
        ensure_safe_parent(_tree(tmp_path, mode), create=True)


def test_symlink_ancestor_rejected(monkeypatch, tmp_path):
    _fake(monkeypatch, tmp_path, pw_gid=tmp_path.stat().st_gid, gname="signer")
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "link").symlink_to(real)
    with pytest.raises(PermissionError):
        ensure_safe_parent(tmp_path / "link" / "lib" / "x.json", create=True)


def test_user_missing_from_passwd_rejected(monkeypatch, tmp_path):
    import pwd

    _fake(monkeypatch, tmp_path, pw_gid=tmp_path.stat().st_gid, gname="signer")
    def boom(_):
        raise KeyError
    monkeypatch.setattr(pwd, "getpwuid", boom)
    with pytest.raises(PermissionError):
        ensure_safe_parent(_tree(tmp_path, 0o775), create=True)
