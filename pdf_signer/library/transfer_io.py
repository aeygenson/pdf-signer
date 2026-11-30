"""Save bundles and plan additive imports against current library metadata."""

import os
import stat
from collections.abc import Callable, Sequence
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from secrets import token_hex

from pdf_signer.core.fsutil import atomic_write_bytes

from .db import Change, DbProblem, ImageReader, LibraryDb, Snapshot
from .model import (
    MAX_BUNDLE_BYTES,
    MAX_ITEMS,
    ImportResult,
    LibraryError,
    LibraryItem,
    Person,
)
from .transfer import Bundle, build_bundle, parse_bundle


def export_library(db: LibraryDb, path: Path) -> None:
    """Write a snapshot atomically after validating every image."""
    try:
        people, items, pngs = db.export_snapshot(
            max_bytes=MAX_BUNDLE_BYTES * 3 // 4, max_items=MAX_ITEMS
        )
        data = build_bundle(people, items, pngs)
        atomic_write_bytes(path, data, mode=0o600, private_export=True)
    except (OverflowError, MemoryError) as error:
        raise LibraryError("library.export_too_big") from error
    except (DbProblem, OSError) as error:
        raise LibraryError("library.save_failed") from error


def _read_bundle(path: Path) -> Bundle:
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            raise OSError("Expected a regular library bundle")  # noqa: TRY301  # PY-ERR-8: Both regular file checks map to the same import error.
        fd = os.open(
            path,
            os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0),
        )
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise OSError("Expected a regular library bundle")  # noqa: TRY301  # PY-ERR-8: Both regular file checks map to the same import error.
            data = stream.read(MAX_BUNDLE_BYTES + 1)
    except (OSError, MemoryError) as error:
        raise LibraryError("library.import_invalid") from error
    return parse_bundle(data)


def _new_id(prefix: str, length: int, used: set[str]) -> str:
    while (entry_id := prefix + token_hex(length)) in used:
        continue
    used.add(entry_id)
    return entry_id


def _merge_people(
    bundle: Bundle, existing: Sequence[Person]
) -> tuple[list[Person], dict[str, str]]:
    people = list(existing)
    refs = {}
    used = {person.id for person in people}
    for ref, incoming in bundle.people.items():
        if incoming.role is not None:
            match = next((p for p in people if p.role == incoming.role), None)
        else:
            name = (incoming.name or "").casefold()
            match = next(
                (p for p in people if p.name and p.name.casefold() == name), None
            )
        if match is None:
            match = replace(incoming, id=_new_id("p_", 4, used))
            people.append(match)
        refs[ref] = match.id
    return people, refs


def _digests(
    read_png: ImageReader, items: Sequence[LibraryItem], groups: set[tuple[str, str]]
) -> set[tuple[str, str, bytes]]:
    result = set()
    for item in items:
        if (item.person, item.kind) in groups and (
            png := read_png(item.id)
        ) is not None:
            result.add((item.person, item.kind, sha256(png).digest()))
    return result


def _merge_items(
    bundle: Bundle,
    refs: dict[str, str],
    read_png: ImageReader,
    existing: Sequence[LibraryItem],
    label: Callable[[str, str, int], str],
) -> tuple[list[LibraryItem], dict[str, bytes]]:
    if len(existing) > MAX_ITEMS:
        raise LibraryError("library.import_too_many")
    items = list(existing)
    pngs = {}
    used = {item.id for item in items}
    keys = {item.hotkey for item in items}
    groups = {(refs[item.person], item.kind) for item in bundle.items}
    digests = _digests(read_png, items, groups)
    for incoming in bundle.items:
        person = refs[incoming.person]
        key = person, incoming.kind, sha256(incoming.png).digest()
        if key in digests:
            continue
        if len(items) >= MAX_ITEMS:
            raise LibraryError("library.import_too_many")
        digests.add(key)
        hotkey = incoming.hotkey if incoming.hotkey not in keys else None
        keys.add(hotkey)
        count = sum(
            item.person == person and item.kind == incoming.kind for item in items
        )
        item_id = _new_id("s_", 8, used)
        items.append(
            LibraryItem(
                item_id,
                person,
                incoming.kind,
                label(incoming.label, incoming.kind, count + 1),
                *incoming.size,
                incoming.source,
                hotkey,
                incoming.created,
            )
        )
        pngs[item_id] = incoming.png
    return items, pngs


def import_library(
    db: LibraryDb, path: Path, revision: int, label: Callable[[str, str, int], str]
) -> tuple[Snapshot, ImportResult]:
    """Validate a bundle and merge it under the revision-checked write lock."""
    bundle = _read_bundle(path)

    def merge(old: Snapshot, read_png: ImageReader) -> Change[ImportResult]:
        people, refs = _merge_people(bundle, old.people)
        items, pngs = _merge_items(bundle, refs, read_png, old.items, label)
        result = ImportResult(
            len(pngs), len(bundle.items) - len(pngs), len(people) - len(old.people)
        )
        return people, items, pngs, result

    return db.update(revision, merge)
