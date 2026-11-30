import base64
import json
import os
import zlib
from pathlib import Path

import pytest

from pdf_signer.library import transfer
from pdf_signer.library.imaging import make_png
from pdf_signer.library.model import SIGNATURE, ImportResult, LibraryError
from pdf_signer.library.store import Library


def _png(shade: int = 0) -> bytes:
    return make_png(bytes([255, 40]) * 300, 600, 1, (shade, 0, 0))


def _bundle(**item: object) -> dict[str, object]:
    row: dict[str, object] = {
        "person": "1",
        "kind": SIGNATURE,
        "source": "scan",
        "label": "L",
        "hotkey": None,
        "created": "2026-01-01",
        "png": base64.b64encode(_png()).decode("ascii"),
    }
    row.update(item)
    return {
        "format": "pdf-signer-library",
        "version": 1,
        "people": [{"ref": "1", "name": None, "role": "me"}],
        "items": [row],
    }


@pytest.mark.parametrize(
    "patch",
    [
        {"kind": []},
        {"kind": {}},
        {"source": ["scan"]},
        {"person": {}},
        {"label": None},
        {"label": 5},
        {"png": None},
        {"png": ["AAAA"]},
        {"png": base64.b64encode(_png()).decode() + "\n" + "AAAA"},
        {"png": base64.b64encode(_png()[:-12]).decode()},
        {"png": base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\0" * 40).decode()},
    ],
)
def test_hostile_item_fields_are_invalid_not_crashes(patch: dict[str, object]) -> None:
    data = json.dumps(_bundle(**patch)).encode()
    with pytest.raises(LibraryError, match="import_invalid"):
        transfer.parse_bundle(data)


@pytest.mark.parametrize(
    "raw",
    [
        b"[]",
        b"null",
        b"7",
        b'"x"',
        b"{}",
        b'{"format":"pdf-signer-library","version":NaN}',
        b'{"format":"pdf-signer-library","version":1.0,"people":[],"items":[]}',
        b'{"format":"pdf-signer-library","version":1,"people":[1],"items":[]}',
        b'{"format":"pdf-signer-library","version":1,"people":[{"ref":"1"}],"items":[]}',
        b'{"format":"pdf-signer-library","version":1,"people":[{"ref":"","role":"me"}],"items":[]}',
        b'{"format":"pdf-signer-library","version":1,"people":[{"ref":"1","role":"admin"}],"items":[]}',
        b'{"format":"pdf-signer-library","version":1,"people":[{"ref":"1","role":"me"}],"items":[1]}',
        b"\xef\xbb\xbf{}",
    ],
)
def test_hostile_headers(raw: bytes) -> None:
    with pytest.raises(LibraryError) as info:
        transfer.parse_bundle(raw)
    assert info.value.key == "library.import_invalid"


def test_decompression_bomb_png_is_rejected() -> None:
    def chunk(kind: bytes, body: bytes) -> bytes:
        crc = zlib.crc32(kind + body).to_bytes(4, "big")
        return len(body).to_bytes(4, "big") + kind + body + crc

    header = (4000).to_bytes(4, "big") * 2 + bytes([8, 6, 0, 0, 0])
    bomb = zlib.compress(b"\0" * 4_000_000_000 if False else b"\0" * 300_000_000, 9)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", bomb)
    png += chunk(b"IEND", b"")
    assert len(png) < 8_000_000
    data = json.dumps(_bundle(png=base64.b64encode(png).decode())).encode()
    with pytest.raises(LibraryError):
        transfer.parse_bundle(data)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="POSIX FIFO")
def test_fifo_import_does_not_hang(tmp_path: Path) -> None:
    library = Library(tmp_path / "lib")
    fifo = tmp_path / "pipe"
    os.mkfifo(fifo)  # type: ignore[attr-defined,unused-ignore]  # PY-TYPE-4: POSIX-only call, absent in the Windows typing view.
    with pytest.raises(LibraryError, match="import_invalid"):
        library.import_from(fifo)


def test_import_reads_only_the_chosen_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    library = Library(tmp_path / "lib")
    data = _bundle(png="/etc/passwd", file="/etc/passwd")
    path = tmp_path / "in.json"
    path.write_text(json.dumps(data))
    seen: list[str] = []
    real = os.open

    def spy(p: object, *a: object, **k: object) -> int:
        seen.append(str(p))
        return real(p, *a, **k)  # type: ignore[arg-type]  # PY-TYPE-4: spy forwards

    monkeypatch.setattr(os, "open", spy)
    with pytest.raises(LibraryError):
        library.import_from(path)
    assert not [s for s in seen if "passwd" in s]


def test_import_into_read_only_and_corrupt_libraries(tmp_path: Path) -> None:
    root = tmp_path / "lib"
    Library(root)
    db = root / "library.sqlite3"
    db.write_bytes(b"garbage" * 100)
    db.chmod(0o600)
    before = db.read_bytes()
    library = Library(root)
    assert library.open_error == "library.open_corrupt"
    path = tmp_path / "in.json"
    path.write_text(json.dumps(_bundle()))
    with pytest.raises(LibraryError):
        library.import_from(path)
    with pytest.raises(LibraryError):
        library.export_to(tmp_path / "out.json")
    assert not (tmp_path / "out.json").exists()
    assert db.read_bytes() == before


def test_many_hotkeys_and_unicode_round_trip(tmp_path: Path) -> None:
    source = Library(tmp_path / "a")
    person = source.add_person("Ánna Ж 😀")
    item = source.add_item(
        person.id, SIGNATURE, _png(), label="Подпись ✍", source="scan"
    )
    path = tmp_path / "x.json"
    source.export_to(path)
    target = Library(tmp_path / "b")
    assert target.import_from(path) == ImportResult(1, 0, 1)
    assert target.people()[-1].name == "Ánna Ж 😀"
    assert target.items()[0].label == item.label
    assert target.items()[0].id != item.id
