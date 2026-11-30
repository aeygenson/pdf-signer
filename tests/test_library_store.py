import json
import os
import stat
from collections.abc import Callable
from pathlib import Path
from typing import IO, cast

import pytest
from platform_marks import posix_only

from pdf_signer.library.imaging import make_png
from pdf_signer.library.model import INITIALS, SIGNATURE, LibraryError
from pdf_signer.library.store import Library
from pdf_signer.paths import library_dir


@pytest.fixture
def library() -> tuple[Library, Path]:
    root = library_dir()
    root.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    return Library(), root


@pytest.fixture
def png() -> bytes:
    return make_png(bytes([255, 0]) * 300, 600, 1, (0, 0, 0))


def test_mutations_and_restart(library: tuple[Library, Path], png: bytes) -> None:
    lib, root = library
    me, wife = lib.people()
    assert not root.exists()
    other = lib.add_person("  Third  ")
    lib.rename_person(other.id, "Third person")
    lib.move_person(other.id, -1)
    assert [p.id for p in lib.people()] == [me.id, other.id, wife.id]
    entries = [
        lib.add_item(person.id, kind, png, label="Test", source="typed")
        for person in (me, wife)
        for kind in (SIGNATURE, INITIALS)
    ]
    a, b, c, d = entries
    assert [item.hotkey for item in entries] == list("1234")
    more = lib.add_item(me.id, SIGNATURE, png, label="", source="typed")
    assert more.label
    assert more.hotkey is None
    lib.move_item(more.id, -1)
    assert [item.id for item in lib.items(me.id) if item.kind == SIGNATURE] == [
        more.id,
        a.id,
    ]
    lib.set_hotkey(more.id, "1")
    hotkey_item = lib.by_hotkey("1")
    assert hotkey_item is not None
    assert hotkey_item.id == more.id
    assert lib.get(a.id).hotkey is None
    with pytest.raises(LibraryError, match="bad_hotkey"):
        lib.set_hotkey(b.id, "a")
    with pytest.raises(LibraryError, match="empty_name"):
        lib.add_person(" \u0000 ")
    lib.assign_person(c.id, other.id)
    lib.rename_item(d.id, "Wife initials")
    restored = Library()
    assert restored.people() == lib.people()
    assert restored.items() == lib.items()
    assert restored.png_bytes(d.id) == png
    assert lib.delete_person(other.id) == [c.id]
    assert lib.delete_item(b.id)
    assert not lib.delete_item(b.id)
    lib.delete_person(wife.id)
    with pytest.raises(LibraryError, match="last_person"):
        lib.delete_person(me.id)
    assert Library().items() == lib.items()


def test_atomic_failure_and_delete_order(
    library: tuple[Library, Path], png: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    lib, root = library
    person = lib.people()[0]
    first = lib.add_item(
        person.id, SIGNATURE, png, label="private name", source="typed"
    )
    index = root / "library.json"
    saved = index.read_bytes()
    orig = os.replace

    def reject_index(source: Path, target: Path) -> None:
        if target == index:
            raise PermissionError
        orig(source, target)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", reject_index)
        with pytest.raises(LibraryError, match="save_failed"):
            lib.add_item(
                person.id, SIGNATURE, png, label="private name", source="typed"
            )
        with pytest.raises(LibraryError, match="save_failed"):
            lib.delete_item(first.id)
        assert lib.items() == [first]
        assert index.read_bytes() == saved
        assert list((root / "signatures").iterdir()) == [
            root / "signatures" / f"{first.id}.png"
        ]
    assert lib.add_item(person.id, SIGNATURE, png, label="retry", source="typed")
    assert lib.delete_item(first.id)


@posix_only("POSIX mode bits")
def test_modes(library: tuple[Library, Path], png: bytes) -> None:
    lib, root = library
    root.mkdir(mode=0o755)
    directory = root / "signatures"
    directory.mkdir(mode=0o755)
    lib = Library()
    item = lib.add_item(
        lib.people()[0].id, SIGNATURE, png, label="mode", source="typed"
    )
    lib.rename_item(item.id, "rewritten")
    index, image = root / "library.json", directory / f"{item.id}.png"
    for path, mode in (
        (root, 0o700),
        (directory, 0o700),
        (index, 0o600),
        (image, 0o600),
    ):
        assert stat.S_IMODE(path.stat().st_mode) == mode
    image.chmod(0o644)
    index.chmod(0o644)
    Library()
    assert (
        stat.S_IMODE(image.stat().st_mode)
        == stat.S_IMODE(index.stat().st_mode)
        == 0o600
    )


@pytest.mark.parametrize(
    "broken",
    [b"{", b"[]", b'{"version":"1"}', b"x" * 2_000_001],
    ids=["truncated", "array", "wrong-version-type", "oversized"],
)
def test_orphan_recovery(
    library: tuple[Library, Path],
    png: bytes,
    caplog: pytest.LogCaptureFixture,
    broken: bytes,
) -> None:
    lib, root = library
    item = lib.add_item(
        lib.people()[0].id, SIGNATURE, png, label="private name", source="typed"
    )
    index = root / "library.json"
    index.write_bytes(broken)
    recovered = Library()
    assert index.with_suffix(".json.bad").read_bytes() == broken
    assert recovered.png_bytes(item.id) == png
    assert recovered.get(item.id).label != item.label
    assert Library().items() == recovered.items()
    assert str(root) not in caplog.text
    assert item.label not in caplog.text


def test_partial_index_and_missing_or_corrupt_images(
    library: tuple[Library, Path], png: bytes
) -> None:
    lib, root = library
    me = lib.people()[0].id
    a, b, c = [
        lib.add_item(me, SIGNATURE, png, label=str(i), source="typed") for i in range(3)
    ]
    index = root / "library.json"
    data = json.loads(index.read_bytes())
    data["future"] = {"ok": True}
    data["people"] = [{"id": "../escape"}]
    data["items"][1].update(person="p_unknown", hotkey="1")
    data["items"].extend(
        [dict(data["items"][0], id=bad) for bad in ("../x", "/tmp/x", "s_..%2f")]  # noqa: S108  # PY-SEC-3: This literal is test data and is never opened.
    )
    (root / "signatures" / f"{c.id}.png").unlink()
    (root / "signatures" / f"{b.id}.png").write_bytes(b"corrupt")
    index.write_text(json.dumps(data))
    loaded = Library()
    assert [item.id for item in loaded.items()] == [a.id, b.id]
    assert loaded.get(b.id).person == me
    assert loaded.get(b.id).hotkey is None
    with pytest.raises(LibraryError, match="missing_image"):
        loaded.png_bytes(b.id)
    loaded.rename_item(a.id, "Renamed")
    assert json.loads(index.read_bytes())["future"] == {"ok": True}


def test_invalid_images_leave_no_files(library: tuple[Library, Path]) -> None:
    lib, root = library
    images = [
        b"text",
        b"\x00" * 8_000_001,
        make_png(b"\xff", 1, 1, (0, 0, 0)),
        make_png(bytes(600), 600, 1, (0, 0, 0)),
    ]
    for data in images:
        with pytest.raises(LibraryError, match="bad_image"):
            lib.add_item(
                lib.people()[0].id, SIGNATURE, data, label="test", source="typed"
            )
    assert not root.exists()


def test_empty_and_unreadable_index(
    library: tuple[Library, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, root = library
    root.mkdir()
    index = root / "library.json"
    index.write_bytes(b"")
    lib = Library()
    assert len(lib.people()) == 2
    assert not lib.items()
    assert index.read_bytes() == b""
    assert not index.with_suffix(".json.bad").exists()
    opener, original_open = (os, os.open) if os.name == "posix" else (Path, Path.open)

    def deny_index(
        path: Path, *args: object, **kwargs: object
    ) -> int | IO[str] | IO[bytes]:
        if path == index:
            raise PermissionError
        open_path = cast(Callable[..., int | IO[str] | IO[bytes]], original_open)
        return open_path(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(opener, "open", deny_index)
        lib = Library()
        assert len(lib.people()) == 2
        assert not lib.items()
        with pytest.raises(LibraryError, match="save_failed"):
            lib.add_person("Another")
    assert index.read_bytes() == b""


@pytest.mark.parametrize("blocked", ["root", "images"])
def test_blocked_library_directories(
    library: tuple[Library, Path], blocked: str
) -> None:
    _, root = library
    if blocked == "images":
        root.mkdir()
        blocker = root / "signatures"
    else:
        blocker = root
    blocker.write_bytes(b"existing")
    lib = Library()
    with pytest.raises(LibraryError, match="save_failed"):
        lib.add_person("Another")
    assert blocker.read_bytes() == b"existing"
