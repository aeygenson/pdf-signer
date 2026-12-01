import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

import pytest
from platform_marks import posix_only

from pdf_signer import paths
from pdf_signer.core.platform import HostOs
from pdf_signer.library.model import LibraryError
from pdf_signer.library.store import Library
from pdf_signer.settings import Settings

pytestmark = posix_only("POSIX links, modes and FIFOs")


@pytest.mark.parametrize("ancestor", ["normal", "symlink", "writable", "foreign"])
def test_configured_storage_ancestors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ancestor: str
) -> None:
    if sys.platform == "win32":
        pytest.skip("Requires POSIX file owners")
    base = tmp_path / "actual" / "nested"
    monkeypatch.setattr(paths, "current_os", lambda: HostOs.LINUX)
    monkeypatch.setenv("XDG_DATA_HOME", str(base))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(base))
    Library().add_person("Existing")
    Settings(theme="dark").save()
    files = [
        base / "pdf-signer" / name for name in ("library.sqlite3", "settings.json")
    ]
    original = [file.read_bytes() for file in files]

    parent = base.parent
    if ancestor == "symlink":
        link = tmp_path / "alias"
        link.symlink_to(parent, target_is_directory=True)
        monkeypatch.setenv("XDG_DATA_HOME", str(link / base.name))
        monkeypatch.setenv("XDG_CONFIG_HOME", str(link / base.name))
    elif ancestor == "writable":
        parent.chmod(0o777)
    elif ancestor == "foreign":
        original_lstat = Path.lstat

        def lstat(path: Path) -> os.stat_result:
            info = original_lstat(path)
            if path == parent:
                fields = list(info)
                fields[stat.ST_UID] = 12345 if os.geteuid() != 12345 else 12346
                return os.stat_result(fields)
            return info

        monkeypatch.setattr(Path, "lstat", lstat)

    library = Library()
    settings = Settings.load()
    if ancestor == "normal":
        assert library.people()[-1].name == "Existing"
        assert settings.theme == "dark"
    else:
        assert len(library.people()) == 2
        assert settings.theme == "system"
        with pytest.raises(LibraryError, match=r"library.save_failed"):
            library.add_person("Another")
        with pytest.raises(PermissionError):
            settings.save()
        assert [file.read_bytes() for file in files] == original


@pytest.mark.parametrize(
    "entry",
    [
        "root",
        "signatures",
        "library.json",
        "library.json.bad",
        "signatures/s_test.png",
        "library.sqlite3",
    ],
)
def test_links_are_rejected_without_changing_targets(
    tmp_path: Path, entry: str
) -> None:
    root = tmp_path / "library"
    link = root if entry == "root" else root / entry
    link.parent.mkdir(parents=True, exist_ok=True)
    target = tmp_path / "target"
    if entry in ("root", "signatures"):
        target.mkdir()
        target.chmod(0o755)
    else:
        target.write_bytes(b"outside library")
        target.chmod(0o644)
    before = target.stat()
    link.symlink_to(target, target_is_directory=target.is_dir())

    library = Library(root)
    assert target.stat().st_mode == before.st_mode
    with pytest.raises(LibraryError, match="save_failed"):
        library.add_person("Another")
    assert link.is_symlink()


def test_failed_mode_repair_blocks_reads_and_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "library"
    Library(root).add_person("Existing")
    root.chmod(0o755)
    index = root / "library.sqlite3"
    saved = index.read_bytes()

    def deny_chmod(*_args: object, **_kwargs: object) -> NoReturn:
        raise PermissionError

    monkeypatch.setattr(Path, "chmod", deny_chmod)
    monkeypatch.setattr(os, "fchmod", deny_chmod)
    library = Library(root)
    assert len(library.people()) == 2
    with pytest.raises(LibraryError, match="save_failed"):
        library.add_person("Another")
    assert index.read_bytes() == saved


@pytest.mark.parametrize("entry", ["root", "library.sqlite3"])
def test_wrong_owner_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, entry: str
) -> None:
    if sys.platform == "win32":
        pytest.skip("Requires POSIX file owners")
    root = tmp_path / "library"
    Library(root).add_person("Existing")
    index = root / "library.sqlite3"
    target = root if entry == "root" else index
    original_stat = Path.lstat

    def wrong_owner(path: Path) -> os.stat_result:
        info = original_stat(path)
        if path == target:
            fields = list(info)
            fields[stat.ST_UID] = os.geteuid() + 1
            return os.stat_result(fields)
        return info

    monkeypatch.setattr(Path, "lstat", wrong_owner)
    library = Library(root)
    assert len(library.people()) == 2
    with pytest.raises(LibraryError, match="save_failed"):
        library.add_person("Another")


def test_writable_nonsticky_parent_is_rejected(tmp_path: Path) -> None:
    parent = tmp_path / "shared"
    parent.mkdir(mode=0o700)
    root = parent / "library"
    Library(root).add_person("Existing")
    parent.chmod(0o777)
    library = Library(root)
    assert len(library.people()) == 2
    with pytest.raises(LibraryError, match="save_failed"):
        library.add_person("Another")


def test_hardlinked_file_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "library"
    Library(root).add_person("Existing")
    target = tmp_path / "target"
    index = root / "library.sqlite3"
    index.rename(target)
    target.chmod(0o644)
    index.hardlink_to(target)
    library = Library(root)
    assert stat.S_IMODE(target.stat().st_mode) == 0o644
    with pytest.raises(LibraryError, match="save_failed"):
        library.add_person("Another")


@pytest.mark.parametrize(
    ("entry", "swap"),
    [
        ("library.sqlite3", False),
        ("signatures/s_test.png", False),
        ("library.sqlite3", True),
    ],
)
def test_fifo_never_blocks_library_reads(
    tmp_path: Path, entry: str, *, swap: bool
) -> None:
    if sys.platform == "win32":
        pytest.skip("Requires POSIX FIFO creation")
    root = tmp_path / "library"
    library = Library(root)
    library.add_person("Existing")
    index = root / "library.sqlite3"
    if not swap:
        index.unlink()
        if entry != "library.sqlite3":
            (root / "library.json").write_bytes(b"{")
            (root / "signatures").mkdir()
        os.mkfifo(root / entry)

    subprocess.run(  # noqa: S603  # PY-SEC-2: Run a fixed test probe with the current interpreter.
        [
            sys.executable,
            "-c",
            """
import os
import sys
from pathlib import Path
from pdf_signer.library.model import LibraryError
from pdf_signer.library.store import Library

root = Path(sys.argv[1])
index = root / "library.sqlite3"
original_open = os.open

def swap_index(path, *args, **kwargs):
    if path == index:
        index.rename(root / "saved.json")
        os.mkfifo(index)
        os.open = original_open
    return original_open(path, *args, **kwargs)

if sys.argv[2] == "True":
    os.open = swap_index
library = Library(root)
try:
    library.add_person("Another")
except LibraryError as error:
    assert error.key == "library.save_failed"
else:
    raise AssertionError("Unsafe library accepted a mutation")
""",
            str(root),
            str(swap),
        ],
        timeout=5,
        check=True,
    )
    assert (root / entry).is_fifo()
    if entry != "library.sqlite3":
        assert (root / "library.json").read_bytes() == b"{"
