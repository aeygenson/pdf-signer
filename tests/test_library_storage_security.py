import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from pdf_signer.library.model import LibraryError
from pdf_signer.library.store import Library

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX links, modes and FIFOs")


@pytest.mark.parametrize("entry", ["root", "signatures", "library.json", "library.json.bad",
                                   "signatures/s_test.png"])
def test_links_are_rejected_without_changing_targets(tmp_path, entry):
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


def test_failed_mode_repair_blocks_reads_and_writes(tmp_path, monkeypatch):
    root = tmp_path / "library"
    Library(root).add_person("Existing")
    root.chmod(0o755)
    index = root / "library.json"
    saved = index.read_bytes()

    def deny_chmod(*args, **kwargs):
        raise PermissionError

    monkeypatch.setattr(Path, "chmod", deny_chmod)
    monkeypatch.setattr(os, "fchmod", deny_chmod)
    library = Library(root)
    assert len(library.people()) == 2
    with pytest.raises(LibraryError, match="save_failed"):
        library.add_person("Another")
    assert index.read_bytes() == saved


@pytest.mark.parametrize("entry", ["root", "library.json"])
def test_wrong_owner_is_rejected(tmp_path, monkeypatch, entry):
    root = tmp_path / "library"
    Library(root).add_person("Existing")
    index = root / "library.json"
    target = root if entry == "root" else index
    original_stat = Path.lstat

    def wrong_owner(path):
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


def test_writable_nonsticky_parent_is_rejected(tmp_path):
    parent = tmp_path / "shared"
    parent.mkdir(mode=0o700)
    root = parent / "library"
    Library(root).add_person("Existing")
    parent.chmod(0o777)
    library = Library(root)
    assert len(library.people()) == 2
    with pytest.raises(LibraryError, match="save_failed"):
        library.add_person("Another")


def test_hardlinked_file_is_rejected(tmp_path):
    root = tmp_path / "library"
    Library(root).add_person("Existing")
    target = tmp_path / "target"
    index = root / "library.json"
    index.rename(target)
    target.chmod(0o644)
    index.hardlink_to(target)
    library = Library(root)
    assert stat.S_IMODE(target.stat().st_mode) == 0o644
    with pytest.raises(LibraryError, match="save_failed"):
        library.add_person("Another")


@pytest.mark.parametrize(("entry", "swap"), [
    ("library.json", False), ("signatures/s_test.png", False), ("library.json", True),
])
def test_fifo_never_blocks_library_reads(tmp_path, entry, swap):
    root = tmp_path / "library"
    library = Library(root)
    library.add_person("Existing")
    index = root / "library.json"
    if not swap:
        if entry == "library.json":
            index.unlink()
        else:
            # A broken index makes startup attempt to recover orphaned images.
            index.write_bytes(b"{")
        os.mkfifo(root / entry)

    subprocess.run(
        [sys.executable, "-c", """
import os
import sys
from pathlib import Path
from pdf_signer.library.model import LibraryError
from pdf_signer.library.store import Library

root = Path(sys.argv[1])
index = root / "library.json"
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
""", str(root), str(swap)], timeout=5, check=True,
    )
    assert (root / entry).is_fifo()
    if entry != "library.json":
        assert index.read_bytes() == b"{"
