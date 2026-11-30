import subprocess
import sys
from pathlib import Path

import pytest
from test_library_store import _legacy_fixture

from pdf_signer.library.db import LibraryDb
from pdf_signer.library.imaging import make_png
from pdf_signer.library.model import LibraryError, Person
from pdf_signer.library.store import Library

_WORKER = """
import sys
import time
from pathlib import Path

from pdf_signer.library.imaging import make_png
from pdf_signer.library.model import SIGNATURE, LibraryError
from pdf_signer.library.store import Library

root = Path(sys.argv[1])
while not (root.parent / "start").exists():
    time.sleep(0.01)
library = Library(root)
assert library.open_error is None, library.open_error
png = make_png(bytes([255, 0]) * 300, 600, 1, (0, 0, 0))
for i in range(int(sys.argv[3])):
    for attempt in range(100):
        try:
            library.add_item("p_me", SIGNATURE, png, label=f"{sys.argv[2]}-{i}", source="scan")
        except LibraryError as error:
            if error.key not in ("library.busy", "library.changed"):
                raise
            time.sleep(0.01)
        else:
            break
    else:
        raise AssertionError("Could not acquire library after retries")
"""


def _run_workers(root: Path, count: int) -> None:
    argv = [sys.executable, "-c", _WORKER, str(root)]
    with (
        subprocess.Popen([*argv, "first", str(count)]) as first,  # noqa: S603  # PY-SEC-2: Fixed Python probe and separate arguments.
        subprocess.Popen([*argv, "second", str(count)]) as second,  # noqa: S603  # PY-SEC-2: Fixed Python probe and separate arguments.
    ):
        try:
            (root.parent / "start").touch()
            assert first.wait(timeout=45) == 0
            assert second.wait(timeout=45) == 0
        finally:
            for process in (first, second):
                if process.poll() is None:
                    process.kill()


def test_two_processes_add_to_one_library(tmp_path: Path) -> None:
    root = tmp_path / "store"
    _run_workers(root, 8)
    LibraryDb(root / "library.sqlite3").check()
    library = Library(root)
    assert {item.label for item in library.items()} == {
        f"{worker}-{index}" for worker in ("first", "second") for index in range(8)
    }


def test_two_processes_migrate_one_library(tmp_path: Path) -> None:
    root = tmp_path / "store"
    png = make_png(bytes([255, 0]) * 300, 600, 1, (0, 0, 0))
    items = _legacy_fixture(root, png, 8)
    _run_workers(root, 0)
    library = Library(root)
    assert library.items() == items
    assert sorted(path.name for path in (root / "legacy-library").iterdir()) == [
        "library.json",
        "signatures",
    ]
    assert all(library.png_bytes(item.id) == png for item in items)


def test_stale_mutation_reloads_and_emits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = Library(tmp_path), Library(tmp_path)
    seen: list[list[Person]] = []
    first.changed.connect(lambda: seen.append(first.people()))
    commit = first._db.commit

    def interleave(*args: object) -> int:
        second.add_person("Other window")
        return commit(*args)  # type: ignore[arg-type]  # PY-TYPE-4: The wrapper forwards the unchanged commit arguments.

    monkeypatch.setattr(first._db, "commit", interleave)
    with pytest.raises(LibraryError, match=r"library\.changed"):
        first.add_person("Stale writer")
    assert seen == [second.people()]
