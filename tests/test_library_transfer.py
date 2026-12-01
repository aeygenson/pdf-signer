import base64
import json
import os
from pathlib import Path
from typing import cast

import pytest

from pdf_signer.library import db, transfer, transfer_io
from pdf_signer.library.imaging import make_png
from pdf_signer.library.model import INITIALS, SIGNATURE, ImportResult, LibraryError
from pdf_signer.library.store import Library


def _png(color: tuple[int, int, int] = (0, 0, 0)) -> bytes:
    return make_png(bytes([255, 40]) * 300, 600, 1, color)


@pytest.fixture
def bundle() -> dict[str, object]:
    return {
        "format": "pdf-signer-library",
        "version": 1,
        "people": [{"ref": "1", "name": None, "role": "me"}],
        "items": [
            {
                "person": "1",
                "kind": SIGNATURE,
                "source": "scan",
                "label": "Example",
                "hotkey": "1",
                "created": "2026-01-01",
                "png": base64.b64encode(_png()).decode("ascii"),
            }
        ],
    }


def test_round_trip_and_additive_conflicts(tmp_path: Path) -> None:
    source = Library(tmp_path / "source")
    ann = source.add_person("Anna")
    first = source.add_item("p_me", SIGNATURE, _png(), label="S", source="typed")
    second = source.add_item(
        ann.id, INITIALS, _png((0, 0, 1)), label="A", source="scan"
    )
    source.set_hotkey(second.id, "0")
    bundle = tmp_path / "export.json"
    source.export_to(bundle)
    if bundle.stat().st_mode & 0o100:
        pytest.fail("Export unexpectedly executable")
    if os.name != "nt":
        assert bundle.stat().st_mode & 0o777 == 0o600
    content = json.loads(bundle.read_bytes())
    assert content["version"] == 1
    assert content["format"] == "pdf-signer-library"
    assert all("id" not in row for row in content["people"] + content["items"])
    clean = Library(tmp_path / "clean")
    assert clean.import_from(bundle) == ImportResult(2, 0, 1)
    assert [p.name for p in clean.people()] == [None, None, "Anna"]
    assert [(item.label, item.hotkey, item.source) for item in clean.items()] == [
        (first.label, "1", first.source),
        (second.label, "0", second.source),
    ]
    assert [clean.png_bytes(item.id) for item in clean.items()] == [
        _png(),
        _png((0, 0, 1)),
    ]
    mixed = Library(tmp_path / "mixed")
    same_person = mixed.add_person("ANNA")
    existing = mixed.add_item(
        same_person.id, INITIALS, _png(), label="A", source="scan"
    )
    mixed.set_hotkey(existing.id, "0")
    original = mixed.get(existing.id)
    assert mixed.import_from(bundle) == ImportResult(2, 0, 0)
    assert mixed.import_from(bundle) == ImportResult(0, 2, 0)
    assert mixed.items(same_person.id)[0] == original
    assert [item.label for item in mixed.items(same_person.id)] == ["A", "A"]
    assert mixed.items(same_person.id)[1].hotkey is None
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "clean",
        "export.json",
        "mixed",
        "source",
    ]


@pytest.mark.parametrize(
    ("key", "value", "error"),
    [
        ("format", "different", "import_invalid"),
        ("version", 2, "import_version"),
        ("version", "1", "import_invalid"),
        ("version", True, "import_invalid"),
        ("people", [{"ref": "1", "role": "me"}] * 2, "import_invalid"),
        ("people", [None] * 201, "import_too_many"),
        ("items", [None] * 2001, "import_too_many"),
        ("items", {}, "import_invalid"),
    ],
)
def test_invalid_bundle_header_is_atomic(
    tmp_path: Path,
    bundle: dict[str, object],
    key: str,
    value: object,
    error: str,
) -> None:
    library = Library(tmp_path)
    path = tmp_path / "import.json"
    bundle[key] = value
    path.write_text(json.dumps(bundle))
    before = (tmp_path / "library.sqlite3").read_bytes()
    with pytest.raises(LibraryError, match=error):
        library.import_from(path)
    assert (tmp_path / "library.sqlite3").read_bytes() == before


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("person", "unknown"),
        ("person", []),
        ("png", "../secret.png"),
        ("png", "@@@"),
        ("png", "AAAA"),
        ("png", 7),
        ("png", "A" * ((8_000_000 + 2) // 3 * 4 + 1)),
        ("kind", "other"),
        ("source", "other"),
        ("label", []),
        ("created", "\ud800"),
    ],
    ids=[
        "unknown-person",
        "person-type",
        "path-as-png",
        "invalid-base64",
        "non-png",
        "png-type",
        "oversized-base64",
        "unknown-kind",
        "unknown-source",
        "label-type",
        "invalid-created",
    ],
)
def test_invalid_item_rejects_whole_bundle(
    bundle: dict[str, object], key: str, value: object
) -> None:
    items = cast("list[dict[str, object]]", bundle["items"])
    items.append({**items[0], key: value})
    with pytest.raises(LibraryError, match="import_invalid"):
        transfer.parse_bundle(json.dumps(bundle).encode())


def test_local_refs_and_duplicate_content(
    tmp_path: Path, bundle: dict[str, object]
) -> None:
    rows = cast("list[dict[str, object]]", bundle["items"])
    people = cast("list[dict[str, object]]", bundle["people"])
    people[0]["ref"] = "../x"
    rows[0]["person"] = "../x"
    rows[0]["file"] = "../x"
    rows.append({**rows[0], "id": "ignored", "label": "Different"})
    path = tmp_path / "input.json"
    path.write_text(json.dumps(bundle))
    library = Library(tmp_path)
    assert library.import_from(path) == ImportResult(1, 1, 0)
    assert library.items()[0].label == "Example"
    assert not (tmp_path.parent / "x").exists()


@pytest.mark.parametrize(
    "header",
    [b"{", b"\xff", b"[" * 3000 + b"]" * 3000],
    ids=["incomplete", "invalid-utf8", "deeply-nested"],
)
def test_invalid_json(header: bytes) -> None:
    with pytest.raises(LibraryError, match="import_invalid"):
        transfer.parse_bundle(header)


@pytest.mark.parametrize("width", [599, 4001, 0x7FFFFFFF])
def test_png_dimensions_are_bounded_before_decoding(
    bundle: dict[str, object], width: int
) -> None:
    rows = cast("list[dict[str, object]]", bundle["items"])
    png = bytearray(_png())
    png[16:20] = width.to_bytes(4, "big")
    rows[0]["png"] = base64.b64encode(png).decode("ascii")
    with pytest.raises(LibraryError, match="import_invalid"):
        transfer.parse_bundle(json.dumps(bundle).encode())


def test_size_limits_and_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    library = Library(tmp_path / "library")
    path = tmp_path / "big.json"
    path.write_bytes(b"a" * 64)
    monkeypatch.setattr(transfer_io, "MAX_BUNDLE_BYTES", 32)
    monkeypatch.setattr(transfer, "MAX_BUNDLE_BYTES", 32)
    with pytest.raises(LibraryError, match="import_too_big"):
        library.import_from(path)
    with pytest.raises(LibraryError, match="import_invalid"):
        library.import_from(tmp_path)
    with pytest.raises(LibraryError, match="export_too_big"):
        library.export_to(path)
    assert path.read_bytes() == b"a" * 64


def test_existing_library_over_import_limit_is_preserved(
    tmp_path: Path, bundle: dict[str, object], monkeypatch: pytest.MonkeyPatch
) -> None:
    library = Library(tmp_path)
    item = library.add_item("p_me", SIGNATURE, _png(), label="Original", source="scan")
    path = tmp_path / "input.json"
    bundle["items"] = []
    path.write_text(json.dumps(bundle))
    monkeypatch.setattr(transfer_io, "MAX_ITEMS", 0)
    with pytest.raises(LibraryError, match="import_too_many"):
        library.import_from(path)
    assert library.items() == [item]


def test_import_rollback_after_blobs_written(
    tmp_path: Path,
    bundle: dict[str, object],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "input.json"
    path.write_text(json.dumps(bundle))
    library = Library(tmp_path)
    db_path = tmp_path / "library.sqlite3"
    saved = db_path.read_bytes()
    write_items = db._write_items

    def fail_items(*args: object) -> None:
        write_items(*args)  # type: ignore[arg-type]  # PY-TYPE-4: Forward the exact injected arguments before simulating failure.
        raise db.DbProblem("io")

    monkeypatch.setattr(db, "_write_items", fail_items)
    with pytest.raises(LibraryError, match="save_failed"):
        library.import_from(path)
    assert not library.items()
    assert db_path.read_bytes() == saved


def test_export_refuses_library_path_and_keeps_target_on_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    library = Library(tmp_path)
    with pytest.raises(LibraryError, match="save_failed"):
        library.export_to(tmp_path / "library.sqlite3")
    path = tmp_path / "export.json"
    path.write_bytes(b"old export")

    def deny(*_args: object) -> None:
        raise PermissionError

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", deny)
        with pytest.raises(LibraryError, match="save_failed"):
            library.export_to(path)
    assert path.read_bytes() == b"old export"
    assert not list(tmp_path.glob("*.tmp"))
