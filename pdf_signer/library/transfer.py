"""Encode and validate versioned signature library bundles."""

import base64
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .legacy import created, image_size
from .model import (
    HOTKEYS,
    KINDS,
    MAX_BUNDLE_BYTES,
    MAX_BYTES,
    MAX_ITEMS,
    MAX_PEOPLE,
    LibraryError,
    LibraryItem,
    Person,
    clean_name,
)

_FORMAT = "pdf-signer-library"
_INVALID = "library.import_invalid"


@dataclass(frozen=True, slots=True)
class BundleItem:
    """Hold a validated imported image and its metadata."""

    person: str
    kind: str
    label: str
    source: str
    hotkey: str | None
    created: str
    png: bytes
    size: tuple[int, int]


@dataclass(frozen=True, slots=True)
class Bundle:
    """Hold imported people keyed by bundle-local references."""

    people: dict[str, Person]
    items: list[BundleItem]


def build_bundle(
    people: Sequence[Person], items: Sequence[LibraryItem], pngs: Mapping[str, bytes]
) -> bytes:
    """Encode a complete library snapshot using local person references."""
    if len(people) > MAX_PEOPLE or len(items) > MAX_ITEMS:
        raise LibraryError("library.export_too_big")
    refs = {person.id: str(pos) for pos, person in enumerate(people, 1)}
    rows = []
    encoded_size = 0
    for item in items:
        png = pngs.get(item.id)
        if png is None or image_size(png) != (item.width, item.height):
            raise LibraryError("library.missing_image")
        encoded_size += ((len(png) + 2) // 3) * 4
        if encoded_size > MAX_BUNDLE_BYTES:
            raise LibraryError("library.export_too_big")
        rows.append(
            {
                "person": refs[item.person],
                "kind": item.kind,
                "label": item.label,
                "source": item.source,
                "hotkey": item.hotkey,
                "created": item.created,
                "png": base64.b64encode(png).decode("ascii"),
            }
        )
    data = json.dumps(
        {
            "format": _FORMAT,
            "version": 1,
            "exported": created(),
            "people": [
                {"ref": refs[p.id], "name": p.name, "role": p.role} for p in people
            ],
            "items": rows,
        },
        ensure_ascii=True,
    ).encode()
    if len(data) > MAX_BUNDLE_BYTES:
        raise LibraryError("library.export_too_big")
    return data


def _parse_person(raw: object) -> Person:
    if not isinstance(raw, dict):
        raise LibraryError(_INVALID)
    ref, name, role = raw.get("ref"), raw.get("name"), raw.get("role")
    if (
        not isinstance(ref, str)
        or not 1 <= len(ref) <= 20
        or role not in (None, "me", "wife")
    ):
        raise LibraryError(_INVALID)
    if name is not None and not isinstance(name, str):
        raise LibraryError(_INVALID)
    name = (clean_name(name) or None) if name is not None else None
    if name is None and role is None:
        raise LibraryError(_INVALID)
    return Person(ref, name, role)


def _parse_image(encoded: object) -> tuple[bytes, tuple[int, int]]:
    if not isinstance(encoded, str) or len(encoded) > (MAX_BYTES + 2) // 3 * 4:
        raise LibraryError(_INVALID)
    try:
        png = base64.b64decode(encoded, validate=True)
        size = image_size(png)
    except (ValueError, LibraryError) as error:
        raise LibraryError(_INVALID) from error
    return png, size


def _parse_item(raw: object, people: Mapping[str, Person]) -> BundleItem:
    if not isinstance(raw, dict):
        raise LibraryError(_INVALID)
    ref, kind, source = raw.get("person"), raw.get("kind"), raw.get("source")
    label, hotkey, time = raw.get("label"), raw.get("hotkey"), raw.get("created")
    if (
        not isinstance(ref, str)
        or ref not in people
        or kind not in KINDS
        or source not in ("typed", "scan")
        or not isinstance(label, str)
    ):
        raise LibraryError(_INVALID)
    if isinstance(time, str) and len(time) <= 40:
        if not _valid_text(time):
            raise LibraryError(_INVALID)
    else:
        time = created()
    png, size = _parse_image(raw.get("png"))
    return BundleItem(
        ref,
        kind,
        clean_name(label),
        source,
        hotkey if hotkey in HOTKEYS else None,
        time,
        png,
        size,
    )


def _valid_text(value: str) -> bool:
    # JSON can decode lone UTF-16 surrogates that SQLite cannot store as text.
    return all(not 0xD800 <= ord(character) <= 0xDFFF for character in value)


def _decode(data: bytes) -> Bundle:
    raw = json.loads(data.decode("utf-8"))
    if not isinstance(raw, dict) or raw.get("format") != _FORMAT:
        raise LibraryError(_INVALID)
    version = raw.get("version")
    if type(version) is int and version > 1:
        raise LibraryError("library.import_version")
    if type(version) is not int or version != 1:
        raise LibraryError(_INVALID)
    people, items = raw.get("people"), raw.get("items")
    if not isinstance(people, list) or not isinstance(items, list):
        raise LibraryError(_INVALID)
    if len(people) > MAX_PEOPLE or len(items) > MAX_ITEMS:
        raise LibraryError("library.import_too_many")
    by_ref = {}
    for row in people:
        person = _parse_person(row)
        if person.id in by_ref:
            raise LibraryError(_INVALID)
        by_ref[person.id] = person
    return Bundle(by_ref, [_parse_item(row, by_ref) for row in items])


def parse_bundle(data: bytes) -> Bundle:
    """Validate all records and images before any database change."""
    if len(data) > MAX_BUNDLE_BYTES:
        raise LibraryError("library.import_too_big")
    try:
        return _decode(data)
    except (ValueError, RecursionError, MemoryError) as error:
        raise LibraryError(_INVALID) from error
