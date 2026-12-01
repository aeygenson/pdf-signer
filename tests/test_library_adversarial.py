import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from test_library_store import _legacy_fixture

from pdf_signer.library.imaging import make_png
from pdf_signer.library.store import Library


def _png(shade: int = 0) -> bytes:
    return make_png(bytes([255, 40]) * 300, 600, 1, (shade, 0, 0))


def _tree(root: Path) -> dict[str, bytes | None]:
    return {
        str(p.relative_to(root)): p.read_bytes() if p.is_file() else None
        for p in sorted(root.rglob("*"))
    }


@pytest.mark.parametrize(
    "index",
    [b"{not json", b'{"version": 7, "people": [], "items": []}', b"x" * 2_100_000],
    ids=["invalid-json", "wrong-version", "oversized"],
)
def test_bad_index_adopts_images_and_keeps_index(tmp_path: Path, index: bytes) -> None:
    item = _legacy_fixture(tmp_path, _png(), 1)[0]
    (tmp_path / "library.json").write_bytes(index)
    library = Library(tmp_path)
    assert library.open_error is None
    assert library.notice == "library.migrated"
    assert [library.png_bytes(i.id) for i in library.items()] == [_png()]
    assert library.items()[0].id == item.id
    assert (tmp_path / "legacy-library/library.json").read_bytes() == index
    assert (tmp_path / "legacy-library/signatures" / f"{item.id}.png").is_file()


@pytest.mark.parametrize("damage", ["missing", "garbage", "truncated", "size"])
def test_damaged_image_is_skipped_and_kept_in_backup(
    tmp_path: Path, damage: str
) -> None:
    items = _legacy_fixture(tmp_path, _png(), 3)
    victim = tmp_path / "signatures" / f"{items[1].id}.png"
    bad = {
        "missing": None,
        "garbage": b"not a png",
        "truncated": _png()[:40],
        "size": make_png(bytes([255, 40]) * 350, 700, 1, (0, 0, 0)),
    }[damage]
    if bad is None:
        victim.unlink()
    else:
        victim.write_bytes(bad)
    library = Library(tmp_path)
    assert library.open_error is None
    assert library.notice == "library.migrated_partial"
    assert library.notice_args == {"n": 1}
    assert [i.id for i in library.items()] == [items[0].id, items[2].id]
    assert library.png_bytes(items[2].id) == _png()
    kept = tmp_path / "legacy-library/signatures" / victim.name
    assert kept.exists() == (bad is not None)
    if bad is not None:
        assert kept.read_bytes() == bad


def test_empty_legacy_library_migrates(tmp_path: Path) -> None:
    (tmp_path / "library.json").write_text(
        json.dumps({"version": 1, "people": [], "items": []})
    )
    library = Library(tmp_path)
    assert library.open_error is None
    assert library.items() == []
    assert (tmp_path / "legacy-library/library.json").is_file()


def test_stray_legacy_file_after_migration_is_not_imported(tmp_path: Path) -> None:
    items = _legacy_fixture(tmp_path, _png(), 1)
    Library(tmp_path)
    (tmp_path / "library.json").write_text(
        json.dumps({"version": 1, "people": [], "items": []})
    )
    library = Library(tmp_path)
    assert library.items() == items
    assert not (tmp_path / "library.json").exists()
    assert (tmp_path / "legacy-library/library.json.1").is_file()


@pytest.mark.skipif(os.name == "nt", reason="POSIX modes and links")
def test_unsafe_legacy_image_does_not_lose_old_files(tmp_path: Path) -> None:
    items = _legacy_fixture(tmp_path, _png(), 1)
    outside = tmp_path / "outside.png"
    outside.write_bytes(_png())
    image = tmp_path / "signatures" / f"{items[0].id}.png"
    image.unlink()
    image.symlink_to(outside)
    before = _tree(tmp_path)
    library = Library(tmp_path)
    assert library.open_error is not None
    assert library.items() == []
    assert not (tmp_path / "library.sqlite3").exists()
    assert {k: v for k, v in _tree(tmp_path).items() if "migrating" not in k} == before


_CRASH = textwrap.dedent(
    """
    import os, sys
    from pathlib import Path
    from pdf_signer.library import migrate
    name, root = sys.argv[1], Path(sys.argv[2])
    real = getattr(migrate, name)
    def hook(*args, **kw):
        result = real(*args, **kw)
        if name != "_move_to_backup" or args[0].name == sys.argv[3]:
            os._exit(77)
        return result
    setattr(migrate, name, hook)
    from pdf_signer.library.store import Library
    Library(root)
    """
)


@pytest.mark.parametrize(
    ("hook", "which"),
    [
        ("_flush", ""),
        ("_compare", ""),
        ("_publish", ""),
        ("_move_to_backup", "library.json"),
        ("_move_to_backup", "library.json.bad"),
        ("_move_to_backup", "signatures"),
    ],
)
def test_hard_kill_at_each_step_then_rerun(
    tmp_path: Path, hook: str, which: str
) -> None:
    clean = tmp_path / "clean"
    killed = tmp_path / "killed"
    for root in (clean, killed):
        root.mkdir(mode=0o700)
        _legacy_fixture(root, _png(), 2)
        (root / "library.json.bad").write_bytes(b"bad")
    Library(clean)
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    result = subprocess.run(  # noqa: S603  # PY-SEC-2: Fixed interpreter and test script.
        [sys.executable, "-c", _CRASH, hook, str(killed), which],
        env=env,
        capture_output=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 77, result.stderr
    # Nothing is lost at the moment of the crash.
    assert (killed / "library.json").exists() or (
        killed / "legacy-library/library.json"
    ).exists()
    again = Library(killed)
    assert again.open_error is None
    expected = Library(clean)
    assert [(i.label, i.hotkey) for i in again.items()] == [
        (i.label, i.hotkey) for i in expected.items()
    ]
    assert [again.png_bytes(i.id) for i in again.items()] == [_png(), _png()]
    left = {k for k in _tree(killed) if "migrating" in k or "pending" in k}
    assert not left or all("pending" in k for k in left), left
    assert _shape(killed) == _shape(clean)


def _shape(root: Path) -> list[str]:
    return sorted(k for k in _tree(root) if "pending" not in k)
